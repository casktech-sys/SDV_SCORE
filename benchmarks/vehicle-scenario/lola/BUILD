load("@rules_cc//cc:defs.bzl", "cc_binary")

# Copy this folder to score/mw/com/performance_benchmarks/vehicle_scenario in eclipse-score/communication v0.7.0.
cc_binary(
    name = "scenario_lola",
    srcs = ["scenario_lola.cpp"],
    features = ["aborts_upon_exception"],
    visibility = ["//visibility:public"],
    deps = ["//score/mw/com"],
)
