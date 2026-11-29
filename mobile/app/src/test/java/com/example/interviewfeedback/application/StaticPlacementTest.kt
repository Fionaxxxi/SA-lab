package com.example.interviewfeedback.application

import com.example.interviewfeedback.transport.ExperimentFiles
import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Test

class StaticPlacementTest {
    @Test fun generatedPlansMatchKotlinAndUseExistingImport() {
        val cases = listOf(
            Triple("mixed", PlanMode.MANUAL_MIXED, 3180L),
            Triple("local", PlanMode.LOCAL, 0L),
            Triple("remote", PlanMode.REMOTE, 0L),
            Triple("tie", PlanMode.LOCAL, 4L),
        )
        for ((name, mode, expectedCost) in cases) {
            val record = javaClass.getResourceAsStream("/s4/$name.json")!!.use {
                JSONObject(it.bufferedReader().readText())
            }
            val profile = record.getJSONObject("profile").getJSONObject("modules")
            val costs = listOf(Module.M1, Module.M2, Module.M3, Module.M4).associateWith { node ->
                val row = profile.getJSONObject(node.name)
                StaticPlacement.Cost(row.getLong("phone_ms"), row.getLong("desktop_ms"),
                    row.getLong("upload_ms"), row.getLong("download_ms"),
                    row.getLong("rtt_ms"), row.getLong("codec_ms"))
            }
            val result = StaticPlacement.solve(costs)
            val run = ExperimentFiles.run(record.getJSONObject("run").toString().toByteArray())
            assertEquals(expectedCost, result.costMs)
            assertEquals(record.getLong("cost_ms"), result.costMs)
            assertEquals(mode, result.mode)
            assertEquals(result.mode, run.plan.mode)
            assertEquals(result.remote, run.plan.assignments.filterValues { it == Executor.REMOTE }.keys)
        }
    }
}
