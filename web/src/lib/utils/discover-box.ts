/**
 * Find the Tonado box in the home network when `tonado.local` does not resolve.
 *
 * Android browsers often cannot resolve mDNS names, so after the setup wizard
 * has moved the box from its own setup network into the home WiFi, a phone has
 * no address to open. The box gets its IP from the router only after the
 * switch, at which point the wizard page can no longer ask it.
 *
 * We therefore probe the usual home-network ranges for a file only Tonado
 * serves. An `<img>` load is used on purpose: it needs no CORS headers (the
 * box only sends them during setup) and tells a Tonado box apart from a router
 * that answers on every path, because the router returns HTML, not an image.
 */

/** Common private /24 ranges of home routers, most frequent first. */
export const COMMON_SUBNETS: readonly string[] = [
	'192.168.178', // Fritz!Box
	'192.168.0',
	'192.168.1',
	'192.168.2',
	'192.168.10',
	'192.168.100',
	'10.0.0',
	'10.0.1',
];

/** A static file that only the Tonado frontend serves (see web/static). */
export const PROBE_PATH = '/icon-192.svg';

export type ImageProbe = (url: string, timeoutMs: number) => Promise<boolean>;

/** Resolve true when `url` loads as an image, false on error or timeout. */
export const probeImage: ImageProbe = (url, timeoutMs) =>
	new Promise((resolve) => {
		const img = new Image();
		let done = false;
		const finish = (ok: boolean) => {
			if (done) return;
			done = true;
			clearTimeout(timer);
			// Drop the request so abandoned probes do not pile up.
			img.onload = img.onerror = null;
			img.src = '';
			resolve(ok);
		};
		const timer = setTimeout(() => finish(false), timeoutMs);
		img.onload = () => finish(true);
		img.onerror = () => finish(false);
		img.src = url;
	});

export interface ScanOptions {
	subnets?: readonly string[];
	/** Probes in flight at once. */
	concurrency?: number;
	timeoutMs?: number;
	probe?: ImageProbe;
	signal?: AbortSignal;
}

/**
 * Probe every host of the given /24 ranges. Resolves with the first IP that
 * serves the Tonado probe file, or null when none does or the scan is aborted.
 */
export async function scanForBox(opts: ScanOptions = {}): Promise<string | null> {
	const subnets = opts.subnets ?? COMMON_SUBNETS;
	const concurrency = opts.concurrency ?? 40;
	const timeoutMs = opts.timeoutMs ?? 1200;
	const probe = opts.probe ?? probeImage;
	const signal = opts.signal;

	const hosts: string[] = [];
	for (const subnet of subnets) {
		for (let n = 1; n <= 254; n++) hosts.push(`${subnet}.${n}`);
	}

	let next = 0;
	let found: string | null = null;

	async function worker(): Promise<void> {
		while (found === null && !signal?.aborted) {
			const i = next++;
			if (i >= hosts.length) return;
			const host = hosts[i];
			if (await probe(`http://${host}${PROBE_PATH}`, timeoutMs)) {
				if (found === null) found = host;
				return;
			}
		}
	}

	await Promise.all(Array.from({ length: concurrency }, worker));
	return signal?.aborted ? null : found;
}
