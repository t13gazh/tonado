/**
 * Typed API client for the Tonado backend.
 */

import { t } from '$lib/i18n';

const BASE = '/api';
const DEFAULT_TIMEOUT = 15_000; // 15s

/** Structured API error with status code and user-friendly message. */
export class ApiError extends Error {
	status: number;
	userMessage: string;

	constructor(message: string, status: number, userMessage?: string) {
		super(message);
		this.name = 'ApiError';
		this.status = status;
		this.userMessage = userMessage ?? message;
	}
}

/**
 * Map raw fetch errors and HTTP status codes to user-friendly messages.
 */
function toApiError(err: unknown, status?: number): ApiError {
	// Network error (backend unreachable)
	if (err instanceof TypeError && (err.message.includes('fetch') || err.message.includes('network') || err.message.includes('Failed'))) {
		return new ApiError(err.message, 0, t('error.network'));
	}
	// AbortError from timeout
	if (err instanceof DOMException && err.name === 'AbortError') {
		return new ApiError('Request timed out', 408, t('error.timeout'));
	}
	// Already an ApiError
	if (err instanceof ApiError) return err;
	// HTTP status-based
	if (status === 401) return new ApiError(String(err), 401, t('error.unauthorized'));
	if (status === 403) return new ApiError(String(err), 403, t('error.forbidden'));
	if (status === 404) return new ApiError(String(err), 404, t('error.not_found'));
	if (status === 429) return new ApiError(String(err), 429, t('error.rate_limited'));
	if (status !== undefined && status >= 500) return new ApiError(String(err), status, t('error.server'));
	// Deliberate rejections (400/409/415/422): the backend's detail is written for
	// parents and says more than a generic line ever could ("Diese Liste ist noch
	// leer."). Anything else keeps the mapped message.
	if (status !== undefined && [400, 409, 415, 422].includes(status)) {
		const detail = err instanceof Error ? err.message.trim() : String(err).trim();
		if (detail) return new ApiError(detail, status, detail);
	}
	// Generic
	return new ApiError(String(err), status ?? 0, t('error.generic'));
}

export type ContentType = 'folder' | 'stream' | 'podcast' | 'playlist' | 'command';

export interface PlayerState {
	state: 'playing' | 'paused' | 'stopped';
	volume: number;
	/** The parents' maximum volume; 100 = none. The slider stops here. */
	volume_limit: number;
	current_track: string;
	current_album: string;
	elapsed: number;
	duration: number;
	playlist_length: number;
	playlist_position: number;
	repeat_mode: 'off' | 'all' | 'single';
	current_uri: string;
	is_stream: boolean;
	loading: boolean;
	shuffle: boolean;
}

export interface CardMapping {
	card_id: string;
	name: string;
	content_type: 'folder' | 'stream' | 'podcast' | 'playlist' | 'command';
	content_path: string;
	cover_path: string | null;
	resume_position: number;
}

export interface CardCreate {
	card_id: string;
	name: string;
	content_type: string;
	content_path: string;
	cover_path?: string;
}

export interface HardwareAudioOutput {
	name: string;
	type: string;
	device: string;
	recommended: boolean;
}

export interface HardwareDetection {
	pi: {
		model: string;
		revision: string;
		ram_mb: number;
		has_wifi: boolean;
		has_bluetooth: boolean;
		supported: boolean;
	};
	rfid: {
		reader: string;
		device: string;
	};
	audio: HardwareAudioOutput[];
	gyro_detected: boolean;
	battery_detected: boolean;
	gpio_available: boolean;
	is_mock: boolean;
}

export interface HardwareStatus extends HardwareDetection {
	wifi: {
		connected: boolean;
		ssid: string;
		ip: string;
	};
}

async function request<T>(path: string, options?: RequestInit & { timeoutMs?: number }): Promise<T> {
	const { headers: extraHeaders, signal: existingSignal, timeoutMs, ...rest } = options ?? {};
	const token = getAuthToken();

	// Timeout via AbortController (respects existing signal)
	const controller = new AbortController();
	const timeoutId = setTimeout(() => controller.abort(), timeoutMs ?? DEFAULT_TIMEOUT);
	if (existingSignal) {
		existingSignal.addEventListener('abort', () => controller.abort());
	}

	let res: Response;
	try {
		res = await fetch(`${BASE}${path}`, {
			headers: {
				'Content-Type': 'application/json',
				...(token ? { Authorization: `Bearer ${token}` } : {}),
				...(extraHeaders instanceof Headers
					? Object.fromEntries(extraHeaders.entries())
					: (extraHeaders as Record<string, string>) ?? {}),
			},
			signal: controller.signal,
			...rest,
		});
	} catch (err) {
		clearTimeout(timeoutId);
		throw toApiError(err);
	}
	clearTimeout(timeoutId);

	if (!res.ok) {
		let detail = res.statusText;
		try {
			const body = await res.json();
			// FastAPI answers a validation error with a LIST of objects. Passing
			// that on unchanged printed "[object Object]" at the parent.
			if (typeof body.detail === 'string') detail = body.detail;
		} catch { /* no JSON body */ }
		throw toApiError(new Error(detail), res.status);
	}
	return res.json();
}

// Player API
export const player = {
	state: () => request<PlayerState>('/player/state'),
	play: () => request<void>('/player/play', { method: 'POST' }),
	pause: () => request<void>('/player/pause', { method: 'POST' }),
	toggle: () => request<void>('/player/toggle', { method: 'POST' }),
	stop: () => request<void>('/player/stop', { method: 'POST' }),
	next: () => request<void>('/player/next', { method: 'POST' }),
	previous: () => request<void>('/player/previous', { method: 'POST' }),
	volume: (volume: number) =>
		request<void>('/player/volume', { method: 'POST', body: JSON.stringify({ volume }) }),
	seek: (position: number) =>
		request<void>('/player/seek', { method: 'POST', body: JSON.stringify({ position }) }),
	toggleRandom: () => request<{ shuffle: boolean }>('/player/shuffle', { method: 'POST' }),
	repeat: () => request<{ repeat_mode: string }>('/player/repeat', { method: 'POST' }),
	playFolder: (path: string, startIndex?: number) =>
		request<void>('/player/play-folder', { method: 'POST', body: JSON.stringify({ path, start_index: startIndex }) }),
	playUrl: (url: string) =>
		request<void>('/player/play-url', { method: 'POST', body: JSON.stringify({ url }) }),
	playUrls: (urls: string[], startIndex?: number) =>
		request<void>('/player/play-urls', { method: 'POST', body: JSON.stringify({ urls, start_index: startIndex }) }),
	outputs: () => request<{ id: number; name: string; enabled: boolean }[]>('/player/outputs'),
	toggleOutput: (id: number, enabled: boolean) =>
		request<void>(`/player/outputs/${id}`, { method: 'POST', body: JSON.stringify({ enabled }) }),
};

export interface ScanResult {
	scanned: boolean;
	card_id: string | null;
	has_mapping?: boolean;
	mapping?: CardMapping | null;
}

// Cards API
export const cards = {
	list: () => request<CardMapping[]>('/cards/'),
	get: (id: string) => request<CardMapping>(`/cards/${id}`),
	create: (data: CardCreate) =>
		request<CardMapping>('/cards/', { method: 'POST', body: JSON.stringify(data) }),
	update: (id: string, data: Partial<CardCreate>) =>
		request<CardMapping>(`/cards/${id}`, { method: 'PUT', body: JSON.stringify(data) }),
	delete: (id: string) => request<void>(`/cards/${id}`, { method: 'DELETE' }),
	waitForScan: (timeout = 30, newOnly = false) =>
		request<ScanResult>(`/cards/scan/wait?timeout=${timeout}${newOnly ? '&new_only=true' : ''}`, { timeoutMs: (timeout + 5) * 1000 }),
};

// Library API
export interface MediaFolder {
	name: string;
	path: string;
	track_count: number;
	cover_path: string | null;
	duration_seconds: number;
	mtime: number;
}

export interface MediaTrack {
	filename: string;
	path: string;
	duration_seconds: number;
}

export const library = {
	folders: () => request<MediaFolder[]>('/library/folders'),
	folder: (name: string) => request<MediaFolder>(`/library/folders/${name}`),
	tracks: (name: string) => request<MediaTrack[]>(`/library/folders/${name}/tracks`),
	createFolder: (name: string) => {
		const form = new FormData();
		form.append('name', name);
		const token = getAuthToken();
		return fetch(`${BASE}/library/folders`, {
			method: 'POST',
			body: form,
			...(token ? { headers: { Authorization: `Bearer ${token}` } } : {}),
		}).then((r) => r.json());
	},
	deleteFolder: (name: string) => request<void>(`/library/folders/${name}`, { method: 'DELETE' }),
	renameFolder: (oldName: string, newName: string) =>
		request<MediaFolder>(`/library/folders/${encodeURIComponent(oldName)}`, {
			method: 'PUT',
			body: JSON.stringify({ new_name: newName }),
		}),
	upload: (folder: string, file: File, onProgress?: (pct: number) => void) => {
		return new Promise<void>((resolve, reject) => {
			const xhr = new XMLHttpRequest();
			const form = new FormData();
			form.append('file', file);
			xhr.open('POST', `${BASE}/library/upload/${encodeURIComponent(folder)}`);
			const token = getAuthToken();
			if (token) xhr.setRequestHeader('Authorization', `Bearer ${token}`);
			if (onProgress) {
				xhr.upload.onprogress = (e) => {
					if (e.lengthComputable) onProgress((e.loaded / e.total) * 100);
				};
			}
			xhr.onload = () => (xhr.status < 400 ? resolve() : reject(new ApiError(xhr.statusText, xhr.status)));
			xhr.onerror = () => reject(new ApiError('Upload failed', 0));
			xhr.send(form);
		});
	},
	/**
	 * Upload a cover image for a folder. Hits `POST /library/upload/{folder}/cover`,
	 * which renames the file to `cover.{ext}` so the library scanner picks it up
	 * over any embedded ID3 artwork. Use this instead of `upload()` whenever the
	 * user drops an image file — a raw upload would land as `IMG_1234.jpg` and
	 * never be recognised as cover art.
	 */
	uploadCover: (folder: string, file: File) => {
		return new Promise<void>((resolve, reject) => {
			const xhr = new XMLHttpRequest();
			const form = new FormData();
			form.append('file', file);
			xhr.open('POST', `${BASE}/library/upload/${encodeURIComponent(folder)}/cover`);
			const token = getAuthToken();
			if (token) xhr.setRequestHeader('Authorization', `Bearer ${token}`);
			xhr.onload = () => (xhr.status < 400 ? resolve() : reject(new ApiError(xhr.statusText, xhr.status)));
			xhr.onerror = () => reject(new ApiError('Cover upload failed', 0));
			xhr.send(form);
		});
	},
	stats: () => request<{ total_bytes: number; file_count: number; folder_count: number }>('/library/stats'),
	/**
	 * Build the cover-art URL for a folder or track. Returned URL hits
	 * `GET /api/library/cover?path=…&kind=…`; the backend resolves on-disk
	 * cover.jpg first, embedded APIC/Picture tags as fallback, 404 otherwise.
	 * Callers should feed this into `<CoverArt src=…>` which gracefully falls
	 * back to the deterministic gradient on 404 / missing art.
	 */
	coverUrl: (path: string, kind: 'folder' | 'track'): string =>
		`${BASE}/library/cover?path=${encodeURIComponent(path)}&kind=${kind}`,
};

// Streams API
export interface RadioStation {
	id: number;
	name: string;
	url: string;
	category: string;
	logo_url: string | null;
}

export interface PodcastInfo {
	id: number;
	name: string;
	feed_url: string;
	auto_download: boolean;
	episode_count: number;
	logo_url: string | null;
}

export const streams = {
	listRadio: (category?: string) =>
		request<RadioStation[]>(`/streams/radio${category ? `?category=${category}` : ''}`),
	addRadio: (name: string, url: string) =>
		request<RadioStation>('/streams/radio', { method: 'POST', body: JSON.stringify({ name, url }) }),
	deleteRadio: (id: number) => request<void>(`/streams/radio/${id}`, { method: 'DELETE' }),
	listPodcasts: () => request<PodcastInfo[]>('/streams/podcasts'),
	addPodcast: (name: string, feed_url: string) =>
		request<PodcastInfo>('/streams/podcasts', {
			method: 'POST',
			body: JSON.stringify({ name, feed_url }),
		}),
	deletePodcast: (id: number) => request<void>(`/streams/podcasts/${id}`, { method: 'DELETE' }),
	episodes: (id: number) => request<{ title: string; audio_url: string; published: string | null; duration: string | null; image_url?: string | null }[]>(
		`/streams/podcasts/${id}/episodes`
	),
	refreshPodcast: (id: number) => request<{ new_episodes: number }>(
		`/streams/podcasts/${id}/refresh`, { method: 'POST' }
	),
};

// Playlists API
export interface PlaylistSummary {
	id: number;
	name: string;
	item_count: number;
	duration_seconds: number;
	created_at: string | null;
}

export interface PlaylistItem {
	id: number;
	position: number;
	content_type: string;
	content_path: string;
	title: string | null;
	duration_seconds: number;
	// Backend-resolved cover for stream/podcast items (null for folder/track/playlist).
	thumbnail_url?: string | null;
}

export interface PlaylistDetail extends PlaylistSummary {
	items: PlaylistItem[];
}

export const playlistsApi = {
	list: () => request<PlaylistSummary[]>('/playlists/'),
	get: (id: number) => request<PlaylistDetail>(`/playlists/${id}`),
	create: (name: string) =>
		request<PlaylistSummary>('/playlists/', { method: 'POST', body: JSON.stringify({ name }) }),
	rename: (id: number, name: string) =>
		request<PlaylistSummary>(`/playlists/${id}`, { method: 'PUT', body: JSON.stringify({ name }) }),
	delete: (id: number) => request<void>(`/playlists/${id}`, { method: 'DELETE' }),
	play: (id: number) => request<void>(`/playlists/${id}/play`, { method: 'POST' }),
	addItem: (id: number, content_type: string, content_path: string, title?: string) =>
		request<void>(`/playlists/${id}/items`, {
			method: 'POST',
			body: JSON.stringify({ content_type, content_path, title }),
		}),
	removeItem: (itemId: number) => request<void>(`/playlists/items/${itemId}`, { method: 'DELETE' }),
};

// Auth API
export interface AuthStatus {
	authenticated: boolean;
	tier: string;
	parent_pin_set: boolean;
	expert_pin_set: boolean;
}

let _authToken: string | null = null;

let _onTokenChange: (() => void) | null = null;

/** The auth store listens here, so every login and logout updates it at once. */
export function onAuthTokenChange(listener: () => void): void {
	_onTokenChange = listener;
}

export function setAuthToken(token: string | null): void {
	_authToken = token;
	if (token) localStorage.setItem('tonado.auth.token', token);
	else localStorage.removeItem('tonado.auth.token');
	_onTokenChange?.();
}

export function getAuthToken(): string | null {
	if (!_authToken) _authToken = localStorage.getItem('tonado.auth.token');
	return _authToken;
}

export const authApi = {
	login: async (pin: string) => {
		const res = await request<{ token: string; tier: string }>('/auth/login', {
			method: 'POST',
			body: JSON.stringify({ pin }),
		});
		setAuthToken(res.token);
		return res;
	},
	logout: () => { setAuthToken(null); },
	status: () => request<AuthStatus>('/auth/status'),
	setPin: (tier: string, pin: string) =>
		request<void>('/auth/pin', {
			method: 'POST',
			body: JSON.stringify({ tier, pin }),
		}),
	removePin: (tier: string) =>
		request<void>('/auth/pin', {
			method: 'DELETE',
			body: JSON.stringify({ tier }),
		}),
	sleepTimer: () =>
		request<{ active: boolean; remaining_seconds: number; fading: boolean }>('/auth/sleep-timer'),
	startSleepTimer: (minutes: number) =>
		request<void>('/auth/sleep-timer', { method: 'POST', body: JSON.stringify({ minutes }) }),
	cancelSleepTimer: () => request<void>('/auth/sleep-timer', { method: 'DELETE' }),
	extendSleepTimer: (minutes: number) =>
		request<{ status: string; remaining_seconds: number }>('/auth/sleep-timer/extend', {
			method: 'POST',
			body: JSON.stringify({ minutes }),
		}),
};

// System API
export interface SystemInfoData {
	hostname: string;
	pi_model: string;
	tonado_version: string;
	uptime_seconds: number;
	cpu_temp: number;
	ram_total_mb: number;
	ram_used_mb: number;
	disk_total_gb: number;
	disk_used_gb: number;
	overlay_active: boolean;
	ip_address: string;
}

export interface ComponentHealth {
	status: string;
	detail: string;
	free_mb?: number;
}

export interface SystemHealth {
	mpd: ComponentHealth;
	rfid: ComponentHealth;
	gyro: ComponentHealth;
	audio: ComponentHealth;
	buttons: ComponentHealth;
	storage: ComponentHealth;
	network: ComponentHealth;
	battery: ComponentHealth & { percent?: number; plugged?: boolean };
}

export const systemApi = {
	health: () => request<SystemHealth>('/system/health'),
	info: () => request<SystemInfoData>('/system/info'),
	hardware: () => request<HardwareStatus>('/system/hardware'),
	restart: () => request<void>('/system/restart', { method: 'POST' }),
	shutdown: () => request<void>('/system/shutdown', { method: 'POST' }),
	reboot: () => request<void>('/system/reboot', { method: 'POST' }),
	checkUpdate: () => request<{ available: boolean; improvements: number; changelog?: string; current_version?: string; remote_version?: string }>('/system/update/check'),
	applyUpdate: () => request<{ success: boolean; already_running?: boolean; output?: string; error?: string; old_version?: string; new_version?: string; files_changed?: number; new_commit_hash?: string; no_changes?: boolean }>('/system/update/apply', { method: 'POST' }),
	// Gyro calibration
	gyroRaw: () => request<{ raw: { x: number; y: number; z: number }; mapped: { x: number; y: number; z: number }; calibrated: boolean; axis_map: Record<string, unknown>; gesture: string | null }>('/system/gyro/raw'),
	gyroCalibrateStart: () => request<{ status: string }>('/system/gyro/calibrate/start', { method: 'POST' }),
	gyroCalibrateRest: () => request<{ status: string; samples: number; avg: { x: number; y: number; z: number } }>('/system/gyro/calibrate/rest', { method: 'POST' }),
	gyroCalibrateTilt: () => request<{ status: string; samples: number; avg: { x: number; y: number; z: number } }>('/system/gyro/calibrate/tilt', { method: 'POST' }),
	gyroCalibrateSave: () => request<{ status: string; axis_map: Record<string, unknown>; bias: Record<string, number> }>('/system/gyro/calibrate/save', { method: 'POST' }),
	gyroCalibrateCancel: () => request<{ status: string }>('/system/gyro/calibrate/cancel', { method: 'POST' }),
	gyroFlipForward: () => request<{ status: string; axis_map: Record<string, unknown> }>('/system/gyro/flip-forward', { method: 'POST' }),
	enableOverlay: () => request<void>('/system/overlay/enable', { method: 'POST' }),
	disableOverlay: () => request<void>('/system/overlay/disable', { method: 'POST' }),
	exportBackup: async () => {
		const token = getAuthToken();
		const res = await fetch(`${BASE}/system/backup`, {
			...(token ? { headers: { Authorization: `Bearer ${token}` } } : {}),
		});
		if (!res.ok) throw toApiError(await res.text(), res.status);
		const blob = await res.blob();
		const url = URL.createObjectURL(blob);
		const a = document.createElement('a');
		a.href = url;
		a.download = 'tonado-backup.json';
		a.click();
		URL.revokeObjectURL(url);
	},
	/**
	 * Restores a backup.
	 *
	 * Checks the status, unlike the plain `.then(r => r.json())` it replaced:
	 * a 400 or 413 resolved like a success, so the box's own sentences ("Diese
	 * Datei stammt nicht von Tonado") were swallowed into a generic failure.
	 *
	 * The timeout matters more here than elsewhere: the caller puts a
	 * full-screen waiting state over the page while this runs, and a request
	 * that never settles would leave that screen up with no way out.
	 */
	importBackup: async (file: File) => {
		const form = new FormData();
		form.append('file', file);
		const token = getAuthToken();
		const controller = new AbortController();
		const timeout = setTimeout(() => controller.abort(), 180_000);
		try {
			const res = await fetch(`${BASE}/system/restore`, {
				method: 'POST',
				body: form,
				signal: controller.signal,
				...(token ? { headers: { Authorization: `Bearer ${token}` } } : {}),
			});
			const data = await res.json().catch(() => ({}) as Record<string, unknown>);
			if (!res.ok) {
				const detail = typeof data?.detail === 'string' ? data.detail : res.statusText;
				throw new ApiError(detail, res.status, detail);
			}
			return data as { imported?: { cards: number; config: number } };
		} catch (err) {
			if (err instanceof ApiError) throw err;
			throw toApiError(err);
		} finally {
			clearTimeout(timeout);
		}
	},
};

// Config API
export const config = {
	getAll: () => request<Record<string, unknown>>('/config/'),
	get: (key: string) => request<{ key: string; value: unknown }>(`/config/${key}`),
	set: (key: string, value: unknown) =>
		request<void>('/config/', { method: 'PUT', body: JSON.stringify({ key, value }) }),
};

// Button types
export type ButtonAction = 'volume_up' | 'volume_down' | 'play_pause' | 'next_track' | 'previous_track';
export interface ButtonConfigItem { action: ButtonAction; gpio: number; }
export interface ButtonScanResult { gpio: number | null; detected: boolean; }
export interface ButtonTestEvent { action: ButtonAction; gpio: number | null; }

// Buttons API
export const buttonsApi = {
	freeGpios: () => request<{ gpios: number[] }>('/buttons/free-gpios').then(r => r.gpios),
	getConfig: () => request<ButtonConfigItem[]>('/buttons/config'),
	saveConfig: (buttons: ButtonConfigItem[]) =>
		request<void>('/buttons/config', { method: 'POST', body: JSON.stringify({ buttons }) }),
	clearConfig: () => request<void>('/buttons/config', { method: 'DELETE' }),
	scanStart: () => request<void>('/buttons/scan/start', { method: 'POST' }),
	scanResult: (timeout = 15) => request<ButtonScanResult>(`/buttons/scan/result?timeout=${timeout}`, { timeoutMs: (timeout + 5) * 1000 }),
	scanStop: () => request<void>('/buttons/scan/stop', { method: 'POST' }),
	testStart: (buttons?: ButtonConfigItem[]) =>
		request<void>('/buttons/test/start', {
			method: 'POST',
			body: buttons ? JSON.stringify({ buttons }) : undefined,
		}),
	testEvents: () => request<ButtonTestEvent[]>('/buttons/test/events'),
	testStop: () => request<void>('/buttons/test/stop', { method: 'POST' }),
};

// Setup Wizard API
export interface SetupStatus {
	current_step: string;
	/** `hardware` = short wizard on a finished box (no WLAN, PIN, recovery). */
	mode: 'full' | 'hardware';
	progress: number;
	is_complete: boolean;
	hardware: HardwareDetection | null;
	hardware_changed: boolean;
}

export interface WifiNetwork {
	ssid: string;
	signal: number;
	security: string;
	connected: boolean;
}

/** Source of the scan list — backend serves a cached list captured at boot,
 *  a fresh live scan, an empty result, or mock data on dev machines. */
export type WifiScanSource = 'cache' | 'live' | 'empty' | 'mock';

export interface WifiScanResult {
	networks: WifiNetwork[];
	source: WifiScanSource;
	/** Unix epoch (seconds) when the cached/live scan was captured, or null. */
	scanned_at: number | null;
}

export interface WifiStatus {
	connected: boolean;
	ssid: string;
	ip_address: string;
	signal_strength: number;
}

/** Suggested (or saved) recovery-WiFi credentials shown in the setup wizard. */
export interface RecoveryWifiCredentials {
	ssid: string;
	password: string;
}

export const setupApi = {
	status: () => request<SetupStatus>('/setup/status'),
	detectHardware: () => request<HardwareDetection>('/setup/detect-hardware', { method: 'POST' }),
	wifiScan: () => request<WifiScanResult>('/setup/wifi/scan'),
	wifiStatus: () => request<WifiStatus>('/setup/wifi/status'),
	setupAudio: (device: string) =>
		request<{ success: boolean; device: string; requires_reboot: boolean }>('/setup/audio', {
			method: 'POST',
			body: JSON.stringify({ device }),
		}),
	testAudio: () => request<{ success: boolean }>('/setup/test-audio', { method: 'POST' }),
	firstCardDone: () => request<{ success: boolean }>('/setup/first-card-done', { method: 'POST' }),
	pinDone: () => request<{ success: boolean }>('/setup/pin-done', { method: 'POST' }),
	// Recovery-WiFi step: GET a pre-filled suggestion (default SSID + a
	// freshly generated strong password), POST the (possibly edited) values.
	// Persisted under captive_portal.ap_ssid / .ap_password for the runtime AP.
	recoveryWifiSuggestion: () =>
		request<RecoveryWifiCredentials>('/setup/recovery-wifi'),
	saveRecoveryWifi: (ssid: string, password: string) =>
		request<{ success: boolean }>('/setup/recovery-wifi', {
			method: 'POST',
			body: JSON.stringify({ ssid, password }),
		}),
	/** Finalise setup. `mode` tells the backend whether the box should switch to
	 *  the home WLAN (online) or open its own secured recovery network (offline).
	 *  Defaults to online to match the historical behaviour. */
	complete: (mode: 'online' | 'offline' = 'online') =>
		request<{ success: boolean }>('/setup/complete', {
			method: 'POST',
			body: JSON.stringify({ mode }),
		}),
	reset: (mode: 'full' | 'hardware' = 'full') =>
		request<{ status: string }>('/setup/reset', { method: 'POST', body: JSON.stringify({ mode }) }),
	/** Leave the short hardware flow; undoes a pending audio change. */
	cancelHardware: () => request<{ status: string }>('/setup/cancel-hardware', { method: 'POST' }),
	portalCredentials: () =>
		request<{ ssid: string; password: string }>('/setup/portal/credentials'),
	/** Start the switch from the setup AP to the home WiFi. Returns at once (202);
	 *  the box then drops its own network, so the answer is polled afterwards. */
	wifiSwitch: (ssid: string, password: string = '') =>
		request<{ status: string }>('/setup/wifi/switch', {
			method: 'POST',
			body: JSON.stringify({ ssid, password }),
		}),
	wifiSwitchResult: () =>
		request<{ state: 'idle' | 'running' | 'ok' | 'failed'; error: string | null; ip: string | null }>(
			'/setup/wifi/switch-result',
			{ timeoutMs: 4_000 }
		),
};
