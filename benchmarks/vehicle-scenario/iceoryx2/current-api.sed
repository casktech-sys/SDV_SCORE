# iceoryx2 renamed these calls after 0.5.0. build_iceoryx2.sh applies this for SCENARIO=current.
s/\.remove_stale_resources()/.try_remove_stale_resources()/
s/unable_to_deliver_strategy(UnableToDeliverStrategy::DiscardSample)/backpressure_strategy(BackpressureStrategy::DiscardData)/
s/\.timed_wait_all(/.timed_wait(/
