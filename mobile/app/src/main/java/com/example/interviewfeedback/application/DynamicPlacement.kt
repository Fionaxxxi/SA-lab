package com.example.interviewfeedback.application

/** Consumes already estimated costs. The caller retains provenance of each estimate. */
class DynamicPlacement(
    initialPlan: ExecutionPlan,
    private val minimumSavingMs: Long,
    private val holdMs: Long,
    private val confirmations: Int = 2,
) {
    data class Decision(val plan: ExecutionPlan, val reason: Reason, val savingMs: Long)
    enum class Reason { SAME_PLACEMENT, BELOW_THRESHOLD, HOLDING, CONFIRMING, PUBLISHED }

    private var plan = initialPlan
    private var pending: Set<Module>? = null
    private var count = 0
    private var lastObserved: Long? = null
    private var lastChange: Long? = null

    init { require(minimumSavingMs >= 0 && holdMs >= 0 && confirmations > 0) }

    @Synchronized fun snapshot(): ExecutionPlan = plan

    @Synchronized fun observe(costs: Map<Module, StaticPlacement.Cost>, nowMs: Long): Decision {
        require(nowMs >= 0 && (lastObserved?.let { nowMs > it } ?: true))
        val result = StaticPlacement.solve(costs)
        lastObserved = nowMs
        val currentCost = costs.entries.sumOf { (node, cost) ->
            if (plan.executor(node) == Executor.REMOTE) cost.remoteMs else cost.phoneMs
        }
        val saving = currentCost - result.costMs
        val remote = plan.assignments.filterValues { it == Executor.REMOTE }.keys
        val reason = when {
            result.remote == remote -> Reason.SAME_PLACEMENT
            saving < minimumSavingMs || saving == 0L -> Reason.BELOW_THRESHOLD
            lastChange?.let { nowMs - it < holdMs } == true -> Reason.HOLDING
            else -> null
        }
        if (reason != null) {
            pending = null
            count = 0
            return Decision(plan, reason, saving)
        }
        count = if (pending == result.remote) count + 1 else 1
        pending = result.remote
        if (count < confirmations) return Decision(plan, Reason.CONFIRMING, saving)
        plan = ExecutionPlan("s5-" + java.util.UUID.randomUUID(), plan.deviceId,
            plan.modelVersion, plan.configVersion, result.mode, result.remote)
        lastChange = nowMs
        pending = null
        count = 0
        return Decision(plan, Reason.PUBLISHED, saving)
    }
}
