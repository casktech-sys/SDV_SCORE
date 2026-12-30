// Vehicle scenario, LoLa (score::mw::com) side. Same roles, arguments, payload layout and record
// format as ../iceoryx2/src/main.rs, so run_scenario.sh and analyze.py treat both alike.
//
//   scenario_lola pub <topic> <seconds> <epoch> <record_file>
//   scenario_lola sub <topic>[,<topic>...] <seconds> <hold_ms> <record_file_prefix>
//
// SCENARIO_LOLA_CONFIG names the mw_com_config.json (default: ./mw_com_config.json).
#include "score/mw/com/runtime.h"
#include "score/mw/com/runtime_configuration.h"
#include "score/mw/com/types.h"

#include <fcntl.h>
#include <sys/mman.h>
#include <time.h>
#include <unistd.h>

#include <array>
#include <atomic>
#include <chrono>
#include <condition_variable>
#include <cstdint>
#include <cstdlib>
#include <deque>
#include <iostream>
#include <memory>
#include <mutex>
#include <string>
#include <thread>
#include <tuple>
#include <utility>
#include <vector>

namespace
{

namespace com = score::mw::com;

constexpr std::uint64_t kSecond{1'000'000'000U};
constexpr std::size_t kWordsPerLine{8U};

// Keep in sync with ../iceoryx2/src/main.rs, ../analyze.py and mw_com_config.json
// kDepth: newest samples a subscriber can still read after a delay
struct Camera
{
    static constexpr const char* kName = "camera";
    static constexpr std::size_t kWords = 4U * 1024U * 1024U / 8U;
    static constexpr std::uint64_t kPeriodNs = 33'333'333U;
    static constexpr std::uint64_t kBurst = 1U;
    static constexpr std::size_t kDepth = 3U;
};
struct Radar
{
    static constexpr const char* kName = "radar";
    static constexpr std::size_t kWords = 64U * 1024U / 8U;
    static constexpr std::uint64_t kPeriodNs = 50'000'000U;
    static constexpr std::uint64_t kBurst = 1U;
    static constexpr std::size_t kDepth = 3U;
};
struct State
{
    static constexpr const char* kName = "state";
    static constexpr std::size_t kWords = 256U / 8U;
    static constexpr std::uint64_t kPeriodNs = 1'000'000U;
    static constexpr std::uint64_t kBurst = 1U;
    static constexpr std::size_t kDepth = 64U;
};
struct Diag
{
    static constexpr const char* kName = "diag";
    static constexpr std::size_t kWords = 1024U / 8U;
    static constexpr std::uint64_t kPeriodNs = 100'000'000U;
    static constexpr std::uint64_t kBurst = 16U;
    static constexpr std::size_t kDepth = 32U;
};

template <typename Topic>
using Payload = std::array<std::uint64_t, Topic::kWords>;

template <typename Topic>
struct Interface
{
    template <typename Trait>
    struct Type : public Trait::Base
    {
        using Trait::Base::Base;
        typename Trait::template Event<Payload<Topic>> data{*this, "data"};
    };
};
template <typename Topic>
using Proxy = com::AsProxy<Interface<Topic>::template Type>;
template <typename Topic>
using Skeleton = com::AsSkeleton<Interface<Topic>::template Type>;

std::uint64_t NowNs()
{
    timespec t{};
    clock_gettime(CLOCK_MONOTONIC, &t);
    return static_cast<std::uint64_t>(t.tv_sec) * kSecond + static_cast<std::uint64_t>(t.tv_nsec);
}

void SleepUntil(const std::uint64_t ns)
{
    timespec t{};
    t.tv_sec = static_cast<time_t>(ns / kSecond);
    t.tv_nsec = static_cast<long>(ns % kSecond);
    clock_nanosleep(CLOCK_MONOTONIC, TIMER_ABSTIME, &t, nullptr);
}

template <typename Topic>
bool Fail(const std::string& what)
{
    std::cerr << Topic::kName << ": " << what << std::endl;
    return false;
}

// Records of 4 u64 {seq, t_send, t_done, status} in a mapped file: no system call per record, and
// the data survives when the process is killed. seq is stored + 1, so 0 marks unused records.
class Recorder
{
  public:
    template <typename Topic>
    bool Open(const std::string& path, const std::uint64_t seconds)
    {
        capacity_ = static_cast<std::size_t>(seconds * kSecond / Topic::kPeriodNs * Topic::kBurst) * 2U + 1000U;
        const std::size_t bytes = capacity_ * sizeof(Record);
        const int fd = ::open(path.c_str(), O_RDWR | O_CREAT | O_TRUNC, 0644);
        if ((fd < 0) || (::ftruncate(fd, static_cast<off_t>(bytes)) != 0))
        {
            return false;
        }
        int flags = MAP_SHARED;
#ifdef MAP_POPULATE
        flags |= MAP_POPULATE;
#endif
        void* const data = ::mmap(nullptr, bytes, PROT_READ | PROT_WRITE, flags, fd, 0);
        ::close(fd);
        if (data == MAP_FAILED)
        {
            return false;
        }
        data_ = static_cast<Record*>(data);
        return true;
    }

    void Add(const std::uint64_t seq, const std::uint64_t t_send, const std::uint64_t t_done, const std::uint64_t status)
    {
        if (used_ < capacity_)
        {
            data_[used_] = Record{seq + 1U, t_send, t_done, status};
            ++used_;
        }
    }

  private:
    using Record = std::array<std::uint64_t, 4>;
    Record* data_{nullptr};
    std::size_t capacity_{0U};
    std::size_t used_{0U};
};

template <typename Topic>
bool Publish(const std::uint64_t seconds, const std::uint64_t epoch, const std::string& path)
{
    Recorder records{};
    if (!records.Open<Topic>(path, seconds))
    {
        return Fail<Topic>("cannot write " + path);
    }
    auto specifier = com::InstanceSpecifier::Create(std::string{"scenario/"} + Topic::kName);
    if (!specifier.has_value())
    {
        return Fail<Topic>("bad instance specifier");
    }
    auto skeleton_result = Skeleton<Topic>::Create(specifier.value());
    if (!skeleton_result.has_value())
    {
        return Fail<Topic>("cannot create the skeleton");
    }
    auto& skeleton = skeleton_result.value();
    if (!skeleton.OfferService().has_value())
    {
        return Fail<Topic>("cannot offer the service");
    }

    std::uint64_t seq = epoch << 32U;
    const std::uint64_t end = NowNs() + seconds * kSecond;
    for (std::uint64_t next = NowNs(); next < end; next += Topic::kPeriodNs)
    {
        SleepUntil(next);
        for (std::uint64_t i = 0U; i < Topic::kBurst; ++i, ++seq)
        {
            auto sample = skeleton.data.Allocate();
            if (!sample.has_value())
            {
                const std::uint64_t t = NowNs();
                records.Add(seq, t, t, 1U);
                continue;
            }
            auto& payload = *sample.value();
            payload.fill(seq);
            const std::uint64_t t_send = NowNs();
            payload[1] = t_send;
            // Send() also wakes the subscribers; it does not report a failed wake-up (status 3 in iceoryx2)
            const bool ok = skeleton.data.Send(std::move(sample).value()).has_value();
            records.Add(seq, t_send, NowNs(), ok ? 0U : 2U);
        }
    }
    skeleton.StopOfferService();
    return true;
}

template <typename Topic>
bool Subscribe(const std::uint64_t seconds, const std::uint64_t hold_ms, const std::string& path)
{
    Recorder records{};
    if (!records.Open<Topic>(path, seconds))
    {
        return Fail<Topic>("cannot write " + path);
    }
    auto specifier = com::InstanceSpecifier::Create(std::string{"scenario/"} + Topic::kName);
    if (!specifier.has_value())
    {
        return Fail<Topic>("bad instance specifier");
    }

    const std::uint64_t end = NowNs() + seconds * kSecond;
    std::unique_ptr<Proxy<Topic>> proxy{};
    while (proxy == nullptr)
    {
        auto handles = Proxy<Topic>::FindService(specifier.value());
        if (!handles.has_value())
        {
            return Fail<Topic>("FindService failed");
        }
        if (!handles.value().empty())
        {
            auto created = Proxy<Topic>::Create(handles.value().front());
            if (!created.has_value())
            {
                return Fail<Topic>("cannot create the proxy");
            }
            proxy = std::make_unique<Proxy<Topic>>(std::move(created).value());
        }
        else if (NowNs() >= end)
        {
            return Fail<Topic>("no publisher found");
        }
        else
        {
            std::this_thread::sleep_for(std::chrono::milliseconds{1});
        }
    }

    // LoLa runs the handlers of all topics of a process on its own threads. The handler therefore only
    // takes the samples and their receive time; this thread checks and holds them, as in iceoryx2.
    struct Received
    {
        com::SamplePtr<Payload<Topic>> sample;
        std::uint64_t t_recv;
    };
    std::mutex mutex{};
    std::condition_variable arrived{};
    std::deque<Received> queue{};

    auto& event = proxy->data;
    if (!event.Subscribe(Topic::kDepth).has_value())
    {
        return Fail<Topic>("cannot subscribe");
    }
    // EventReceiveHandler (score::cpp::callback) stores at most 32 bytes: capture two references only.
    struct Inbox
    {
        std::mutex& mutex;
        std::condition_variable& arrived;
        std::deque<Received>& queue;
    } inbox{mutex, arrived, queue};
    const auto handler = [&event, &inbox]() {
        // Fails when this process already holds kDepth samples; analyze.py then sees them as lost.
        std::ignore = event.GetNewSamples(
            [&inbox](com::SamplePtr<Payload<Topic>> sample) noexcept {
                const std::uint64_t t_recv = NowNs();
                const std::lock_guard<std::mutex> lock{inbox.mutex};
                inbox.queue.push_back(Received{std::move(sample), t_recv});
            },
            Topic::kDepth);
        inbox.arrived.notify_one();
    };
    if (!event.SetReceiveHandler(handler).has_value())
    {
        return Fail<Topic>("cannot set the receive handler");
    }

    while (NowNs() < end)
    {
        std::unique_lock<std::mutex> lock{mutex};
        // the timeout only lets the loop see the end of the run
        if (!arrived.wait_for(lock, std::chrono::milliseconds{100}, [&queue]() { return !queue.empty(); }))
        {
            continue;
        }
        const Received received = std::move(queue.front());
        queue.pop_front();
        lock.unlock();

        const auto& words = *received.sample;
        const std::uint64_t seq = words[0];
        bool intact{true};
        for (std::size_t i = kWordsPerLine; i < words.size(); i += kWordsPerLine)
        {
            intact = intact && (words[i] == seq);
        }
        records.Add(seq, words[1], received.t_recv, intact ? 0U : 1U);
        if (hold_ms != 0U)
        {
            std::this_thread::sleep_for(std::chrono::milliseconds{hold_ms});
        }
    }
    // returns only when a running handler has ended
    if (!event.UnsetReceiveHandler().has_value())
    {
        return Fail<Topic>("cannot remove the receive handler");
    }
    queue.clear();
    event.Unsubscribe();
    return true;
}

// Calls f with the topic of that name.
template <typename F>
bool WithTopic(const std::string& name, F f)
{
    if (name == Camera::kName)
    {
        return f(Camera{});
    }
    if (name == Radar::kName)
    {
        return f(Radar{});
    }
    if (name == State::kName)
    {
        return f(State{});
    }
    if (name == Diag::kName)
    {
        return f(Diag{});
    }
    std::cerr << "unknown topic " << name << std::endl;
    return false;
}

std::uint64_t Number(const char* const text)
{
    return std::strtoull(text, nullptr, 10);
}

}  // namespace

int main(int argc, char** argv)
{
    const std::string role = argc == 6 ? argv[1] : "";
    if ((role != "pub") && (role != "sub"))
    {
        std::cerr << "usage: see the comment at the top of scenario_lola.cpp" << std::endl;
        return 2;
    }
    const char* const config = std::getenv("SCENARIO_LOLA_CONFIG");
    com::runtime::InitializeRuntime(
        com::runtime::RuntimeConfiguration{score::filesystem::Path{config != nullptr ? config : "mw_com_config.json"}});

    const std::uint64_t seconds = Number(argv[3]);
    const std::uint64_t epoch_or_hold = Number(argv[4]);
    const std::string path = argv[5];
    if (role == "pub")
    {
        return WithTopic(argv[2], [&](auto topic) {
                   return Publish<decltype(topic)>(seconds, epoch_or_hold, path);
               })
                   ? 0
                   : 1;
    }

    std::atomic<bool> ok{true};
    std::vector<std::thread> threads{};
    std::string names = std::string{argv[2]} + ",";
    for (std::size_t comma = names.find(','); comma != std::string::npos; comma = names.find(','))
    {
        const std::string name = names.substr(0U, comma);
        names.erase(0U, comma + 1U);
        threads.emplace_back([&ok, name, seconds, epoch_or_hold, path]() {
            if (!WithTopic(name, [&](auto topic) {
                    return Subscribe<decltype(topic)>(seconds, epoch_or_hold, path + "." + name + ".rec");
                }))
            {
                ok = false;
            }
        });
    }
    for (auto& thread : threads)
    {
        thread.join();
    }
    return ok ? 0 : 1;
}
