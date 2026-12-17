/**
 * Reactive health store — polls /api/system/health periodically
 * and provides reactive getters for component-level degraded states.
 */

import { systemApi, type SystemHealth } from '$lib/api';

const POLL_INTERVAL = 30_000; // 30s while everything is fine
// While the box is away, 30s is far too slow in both directions: the warning
// arrives late and, worse, it lingers long after the box is back. A reboot
// takes well under a minute, so ask often until it answers again.
const POLL_INTERVAL_OFFLINE = 3_000;

let health = $state<SystemHealth | null>(null);
let loading = $state(false);
let backendReachable = $state(true);
let pollTimer: ReturnType<typeof setTimeout> | null = null;
let polling = false;
// Every start, stop or manual refresh raises this. A loop that is in the
// middle of an await -- up to 15 s when the box is gone -- checks it before
// scheduling the next run, so it retires instead of running on beside the new
// one. Without it, each tap on "retry" against an absent box left another
// three-second loop hammering a Pi that is still booting.
let generation = 0;

/**
 * Ask the box once and write the answer -- unless a newer ask has started.
 *
 * The guard belongs here, not only around the scheduling: a retired request
 * still returns. When the box is booting, the old one is the slow failing one,
 * so without this it lands after the successful one and throws the app back to
 * "the box is not answering" for up to thirty seconds.
 */
async function fetchHealth(meine: number): Promise<void> {
	try {
		loading = true;
		const antwort = await systemApi.health();
		if (meine !== generation) return;
		health = antwort;
		backendReachable = true;
	} catch {
		if (meine !== generation) return;
		// API not reachable — mark backend as offline
		backendReachable = false;
		health = null;
	} finally {
		if (meine === generation) loading = false;
	}
}

/** Poll once, then schedule the next run at the pace the current state needs. */
async function pollLoop(meine: number): Promise<void> {
	await fetchHealth(meine);
	if (!polling || meine !== generation) return;
	pollTimer = setTimeout(() => pollLoop(meine), backendReachable ? POLL_INTERVAL : POLL_INTERVAL_OFFLINE);
}

/** Start polling health status. Call once from layout. */
export function startHealthPolling(): void {
	if (polling) return;
	polling = true;
	generation += 1;
	pollLoop(generation);
}

/** Stop polling (cleanup). */
export function stopHealthPolling(): void {
	polling = false;
	generation += 1;
	if (pollTimer) {
		clearTimeout(pollTimer);
		pollTimer = null;
	}
}

/** Force a refresh now and restart the schedule from this moment. */
export function refreshHealth(): void {
	if (!polling) {
		generation += 1;
		fetchHealth(generation);
		return;
	}
	if (pollTimer) {
		clearTimeout(pollTimer);
		pollTimer = null;
	}
	generation += 1;
	pollLoop(generation);
}

// Reactive getters
export function getHealth(): SystemHealth | null {
	return health;
}

export function isHealthLoading(): boolean {
	return loading;
}

/** True when the backend API itself is unreachable (fetch failed). */
export function isBackendOffline(): boolean {
	return !backendReachable;
}

// Convenience checks
// MPD/Gyro: assume OK until proven otherwise (graceful degradation)
// RFID: assume unavailable until confirmed (gate UI access)
export function isMpdConnected(): boolean {
	if (!health) return true;
	return health.mpd.status === 'connected';
}

export function isRfidAvailable(): boolean {
	if (!health) return false;
	return health.rfid.status === 'connected';
}

export function isGyroAvailable(): boolean {
	if (!health) return true;
	return health.gyro.status === 'connected';
}

/** Charge state of the optional battery, or null when there is none to show. */
export function getBattery(): { percent: number; plugged: boolean } | null {
	const battery = health?.battery;
	if (battery?.status !== 'ok') return null;
	return { percent: battery.percent ?? 0, plugged: battery.plugged ?? false };
}

/** True when health data has been loaded at least once. */
export function isHealthLoaded(): boolean {
	return health !== null;
}

export function isStorageCritical(): boolean {
	if (!health) return false;
	return health.storage.status === 'critical';
}

export function isStorageLow(): boolean {
	if (!health) return false;
	return health.storage.status === 'low' || health.storage.status === 'critical';
}

