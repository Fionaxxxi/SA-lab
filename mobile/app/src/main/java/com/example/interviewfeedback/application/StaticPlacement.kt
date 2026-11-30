package com.example.interviewfeedback.application

/** Minimum cut for per-call phone relay; every remote call returns to the phone. */
object StaticPlacement {
    data class Cost(
        val phoneMs: Long,
        val desktopMs: Long,
        val uploadMs: Long,
        val downloadMs: Long,
        val rttMs: Long,
        val codecMs: Long,
    ) {
        init {
            require(listOf(phoneMs, desktopMs, uploadMs, downloadMs, rttMs, codecMs)
                .all { it in 0L..1_000_000_000L })
        }

        val remoteMs: Long get() = desktopMs + uploadMs + downloadMs + rttMs + codecMs
    }

    data class Result(val remote: Set<Module>, val costMs: Long) {
        val mode: PlanMode get() = when (remote.size) {
            0 -> PlanMode.LOCAL
            4 -> PlanMode.REMOTE
            else -> PlanMode.MANUAL_MIXED
        }
    }

    fun solve(costs: Map<Module, Cost>): Result {
        require(costs.keys == setOf(Module.M1, Module.M2, Module.M3, Module.M4))
        val remote = costs.filterValues { it.remoteMs < it.phoneMs }.keys.toSet()
        return Result(remote, costs.values.sumOf { minOf(it.phoneMs, it.remoteMs) })
    }
}

