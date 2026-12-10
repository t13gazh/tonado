/**
 * Check whether the box answers at an address. An `<img>` load needs no CORS
 * headers (the box only sends them during setup) and tells a Tonado box apart
 * from a router, which returns HTML instead of an image.
 */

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
