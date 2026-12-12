package com.example.interviewfeedback.application

import android.app.ActivityManager
import android.content.Context
import android.content.Intent
import android.content.IntentFilter
import android.net.ConnectivityManager
import android.os.BatteryManager
import android.os.PowerManager
import okhttp3.HttpUrl
import okhttp3.OkHttpClient
import okhttp3.Request
import java.io.IOException
import java.io.InterruptedIOException
import java.net.ConnectException
import java.net.NoRouteToHostException
import java.net.UnknownHostException
import java.util.concurrent.TimeUnit

/** Samples device and gateway conditions on the task worker, before the plan is frozen. */
class PlacementSignals(private val context: Context) {
    data class Sample(
        val reachable: Boolean, val probeMs: Long?, val upKbps: Int?, val downKbps: Int?,
        val lowBattery: Boolean, val lowMemory: Boolean, val probeResult: String,
    ) {
        fun eventLabel() = "AUTO_link=${if (reachable) "up" else "down"}" +
            "_probe=${probeMs ?: "na"}_up=${upKbps ?: "na"}_down=${downKbps ?: "na"}" +
            "_battery=${if (lowBattery) 1 else 0}_memory=${if (lowMemory) 1 else 0}" +
            "_probe_result=$probeResult"

        fun adjust(cost: StaticPlacement.Cost, baselineUpKbps: Double?, baselineDownKbps: Double?): StaticPlacement.Cost {
            fun transfer(ms: Long, baseline: Double?, current: Int?): Long =
                if (baseline != null && current != null && current > 0 && current < baseline)
                    (ms * (baseline / current)).toLong().coerceAtMost(1_000_000_000L)
                else ms
            val local = if (lowBattery || lowMemory)
                (cost.phoneMs + cost.phoneMs / 4).coerceAtMost(1_000_000_000L) else cost.phoneMs
            return cost.copy(
                phoneMs = local,
                uploadMs = transfer(cost.uploadMs, baselineUpKbps, upKbps),
                downloadMs = transfer(cost.downloadMs, baselineDownKbps, downKbps),
                rttMs = if (!reachable) 1_000_000_000L else maxOf(cost.rttMs, probeMs ?: 0),
            )
        }
    }

    private val client = OkHttpClient.Builder().callTimeout(1200, TimeUnit.MILLISECONDS)
        .followRedirects(false).followSslRedirects(false).retryOnConnectionFailure(false).build()

    fun read(endpoint: HttpUrl?): Sample {
        val connectivity = context.getSystemService(ConnectivityManager::class.java)
        val network = connectivity?.activeNetwork
        val link = network?.let { connectivity.getNetworkCapabilities(it) }
        val memory = ActivityManager.MemoryInfo()
        context.getSystemService(ActivityManager::class.java)?.getMemoryInfo(memory)
        val battery = context.registerReceiver(null, IntentFilter(Intent.ACTION_BATTERY_CHANGED))
        val level = battery?.getIntExtra(BatteryManager.EXTRA_LEVEL, -1) ?: -1
        val scale = battery?.getIntExtra(BatteryManager.EXTRA_SCALE, -1) ?: -1
        val plugged = (battery?.getIntExtra(BatteryManager.EXTRA_PLUGGED, 0) ?: 0) != 0
        val saver = context.getSystemService(PowerManager::class.java)?.isPowerSaveMode == true
        val lowBattery = saver || (!plugged && level >= 0 && scale > 0 && level.toLong() * 5 <= scale)
        var probeResult = "NO_ENDPOINT"
        val probe = endpoint?.let { url ->
            val started = System.nanoTime()
            try {
                val health = url.newBuilder().encodedPath("/healthz").query(null).fragment(null).build()
                client.newCall(Request.Builder().url(health).build()).execute().use {
                    probeResult = "HTTP_${it.code}"
                    if (it.isSuccessful) (System.nanoTime() - started) / 1_000_000 else null
                }
            } catch (error: IOException) {
                probeResult = when (error) {
                    is InterruptedIOException -> "TIMEOUT_OR_INTERRUPTED"
                    is UnknownHostException -> "DNS_ERROR"
                    is NoRouteToHostException -> "NO_ROUTE"
                    is ConnectException -> "CONNECT_ERROR"
                    else -> "IO_${error.javaClass.simpleName}"
                }
                null
            }
        }
        return Sample(probe != null, probe, link?.linkUpstreamBandwidthKbps?.takeIf { it > 0 },
            link?.linkDownstreamBandwidthKbps?.takeIf { it > 0 }, lowBattery, memory.lowMemory, probeResult)
    }
}
