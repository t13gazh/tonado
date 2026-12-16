<script lang="ts" module>
	/**
	 * Exported so the parent wizard can branch on CompleteStep's internal state.
	 * `intro`     → tells the parent to get pen and paper, waits for the button
	 * `switching` → the box moves to the home WiFi and speaks its address
	 * `failed`    → the switch failed, user may retry or go back to WiFi step
	 */
	export type CompleteStepStatus = 'intro' | 'switching' | 'failed';
</script>

<script lang="ts">
	import { onMount } from 'svelte';
	import { t } from '$lib/i18n';
	import { ApiError, setupApi, type HardwareDetection, type SystemInfoData, type WifiStatus } from '$lib/api';
	import Icon from '$lib/components/Icon.svelte';
	import InlineError from '$lib/components/InlineError.svelte';
	import QRCode from '$lib/components/setup/QRCode.svelte';

	interface Props {
		hardware: HardwareDetection | null;
		sysInfo: SystemInfoData | null;
		wifiStatus: WifiStatus | null;
		/** Offline-first fork result. `offline` → terminal success screen, the
		 *  box opens its own secured recovery network (no switch/poll/QR-rejoin).
		 *  `online` (or null) → switch to the home WiFi, then poll for the box. */
		internetMode?: 'online' | 'offline' | null;
		buttonCount: number;
		buttonLabels: string[];
		error: string;
		/** Credentials captured by WifiStep — sent with the final WiFi switch. */
		wifiSsid?: string;
		wifiPassword?: string;
		/** Recovery-WLAN credentials (offline mode only). These become the box's
		 *  permanent network; shown on the offline finish screen so the parent can
		 *  reconnect their phone after the box swaps from the open setup AP. */
		recoverySsid?: string;
		recoveryPassword?: string;
		/** Called when the user wants to go back to the WiFi step after a
		 *  failed test or a polling timeout. */
		onBackToWifi?: () => void;
	}

	let {
		hardware,
		sysInfo,
		wifiStatus,
		internetMode = null,
		buttonCount = 0,
		buttonLabels = [],
		error,
		wifiSsid = '',
		wifiPassword = '',
		recoverySsid = '',
		recoveryPassword = '',
		onBackToWifi,
	}: Props = $props();

	// ─── State machine ─────────────────────────────────────────────────────
	// Intro is the default: the parent must be ready to listen before the box
	// leaves its network.
	let status = $state<CompleteStepStatus>('intro');
	let testError = $state<string>('');
	let starting = $state(false);

	/** iOS detection for the Safari/mDNS hint. One-shot on first paint. */
	const isIos = typeof navigator !== 'undefined'
		&& /iPad|iPhone|iPod/.test(navigator.userAgent)
		&& !(window as { MSStream?: unknown }).MSStream;

	// ─── Offline finish ────────────────────────────────────────────────────
	// Offline mode is a terminal screen: no test, no polling, no QR-rejoin. The
	// parent confirms, we call /setup/complete with mode=offline, the box swaps
	// from the open setup AP to its secured recovery network — at which point the
	// phone WILL drop. There is no auto-reconnect to wait for, so we never poll.
	const isOffline = $derived(internetMode === 'offline');
	let offlineFinishing = $state(false);
	let offlineDone = $state(false);
	let offlineError = $state('');
	let showRecoveryPassword = $state(false);

	async function finishOffline() {
		if (offlineFinishing || offlineDone) return;
		offlineFinishing = true;
		offlineError = '';
		try {
			await setupApi.complete('offline');
			offlineDone = true;
		} catch (e) {
			offlineError = e instanceof ApiError ? e.userMessage : t('setup.complete_finish_failed');
		} finally {
			offlineFinishing = false;
		}
	}

	// ─── Derived addresses ─────────────────────────────────────────────────
	// Hostname resolution: prefer sysInfo.hostname, fall back to 'tonado'.
	// `.local` suffix is appended here — sysInfo returns the bare hostname.
	const hostnameBase = $derived(
		(sysInfo?.hostname && sysInfo.hostname.trim() && sysInfo.hostname !== 'unknown')
			? sysInfo.hostname.trim()
			: 'tonado'
	);
	const hostnameFull = $derived(`${hostnameBase}.local`);
	const hostnameUrl = $derived(`http://${hostnameFull}/`);

	// Only known when the box was already on the home WiFi. 192.168.4.1 is its
	// own setup network, useless after the switch.
	const ipAddress = $derived(
		wifiStatus?.ip_address === '192.168.4.1' ? '' : wifiStatus?.ip_address ?? ''
	);
	const ipUrl = $derived(ipAddress ? `http://${ipAddress}/` : '');

	// The IP works on every phone; the mDNS name does not resolve on many Androids.
	const qrValue = $derived(ipUrl || hostnameUrl);

	const wifiName = $derived(wifiSsid || wifiStatus?.ssid || '');

	// ─── Error mapping (Backend → User text) ───────────────────────────────
	/**
	 * Map the backend's deutsche Error-Strings auf SSID-aware Texte.
	 * Das Backend liefert bereits Klartext; wir verfeinern nur, wenn wir die SSID
	 * einblenden können. Bei Unbekanntem wird der Originalfehler 1:1 gezeigt.
	 */
	function mapBackendError(raw: string | null | undefined, ssid: string): string {
		if (!raw) return '';
		const lower = raw.toLowerCase();
		if (ssid) {
			if (lower.includes('passwort') || lower.includes('password') || lower.includes('auth')) {
				return t('setup.wrong_password_with_ssid', { ssid });
			}
			if (lower.includes('nicht gefunden') || lower.includes('not found') || lower.includes('ssid')) {
				return t('setup.ssid_not_found_with_ssid', { ssid });
			}
		}
		if (lower.includes('timeout') || lower.includes('zeit')) {
			return t('setup.complete_test_timeout_error');
		}
		return raw;
	}

	// ─── Switch to the home WiFi ──────────────────────────────────────────
	// There is no way back for the answer: the box drops its own network and
	// speaks its address. Only a failed switch brings "Tonado-Setup" back, so
	// we keep asking for that one case.
	const WATCH_INTERVAL_MS = 3_000;
	let watchTimer: ReturnType<typeof setTimeout> | null = null;

	function stopWatching() {
		if (watchTimer) { clearTimeout(watchTimer); watchTimer = null; }
	}

	function watchForFailure(ssid: string) {
		const tick = async () => {
			try {
				const res = await setupApi.wifiSwitchResult();
				if (res.state === 'failed') {
					testError = mapBackendError(res.error, ssid) || t('setup.wifi_error');
					status = 'failed';
					return;
				}
				if (res.state === 'ok') return;
			} catch {
				/* expected: the setup network is gone */
			}
			watchTimer = setTimeout(tick, WATCH_INTERVAL_MS);
		};
		watchTimer = setTimeout(tick, WATCH_INTERVAL_MS);
	}

	async function startSwitch() {
		if (starting) return;
		starting = true;
		testError = '';
		stopWatching();

		const ssid = wifiSsid || wifiStatus?.ssid || '';
		if (!ssid) {
			// Nothing to switch to, so nothing would be spoken either.
			testError = t('setup.complete_no_wifi');
			status = 'failed';
			starting = false;
			return;
		}
		try {
			await setupApi.wifiSwitch(ssid, wifiPassword);
			watchForFailure(ssid);
			status = 'switching';
		} catch (e) {
			testError = e instanceof ApiError ? e.userMessage : t('setup.wifi_error');
			status = 'failed';
		} finally {
			starting = false;
		}
	}

	// Load the QR library while the setup network is still up: it is fetched
	// lazily, and once the box has left that network the download can never
	// finish, which left a blank white square on the final screen.
	onMount(() => { void import('qrcode'); });

	// Cleanup on unmount.
	$effect(() => stopWatching);

	// Combine an external error from the page with our internal testError.
	const displayError = $derived(testError || error);
</script>

<!-- Polite live region for state transitions — screen readers will read the
     title automatically; the focus is never moved programmatically so sighted
     users are not disoriented either. -->
<div class="flex flex-col items-center gap-6 text-center" role="status" aria-live="polite">
	{#if isOffline}
		<!-- ─── Offline terminal screen ─────────────────────────────────────
		     No test-wifi, no 5-min polling, no QR-rejoin. The box opens its own
		     secured network; the phone will drop and must reconnect manually. -->
		<div class="w-20 h-20 rounded-full bg-green-500/20 flex items-center justify-center">
			<Icon name="check" size={40} class="text-green-500" strokeWidth={2.5} />
		</div>
		<div>
			<h2 class="text-2xl font-bold text-text mb-2">{t('setup.complete_offline_title')}</h2>
			<p class="text-sm text-text-muted max-w-sm mx-auto">{t('setup.complete_offline_body')}</p>
		</div>

		<!-- The hard reality: the phone WILL be disconnected on the AP swap. -->
		<div class="w-full max-w-sm bg-amber-500/10 border border-amber-500/30 rounded-xl p-3 flex items-start gap-2 text-left">
			<Icon name="wifi" size={16} class="text-amber-400 mt-0.5 shrink-0" strokeWidth={2} />
			<p class="text-xs text-text">{t('setup.complete_offline_disconnect')}</p>
		</div>

		<!-- Recovery credentials — the only way back to the box. -->
		{#if recoverySsid}
			<div class="w-full max-w-sm bg-surface-light rounded-xl p-4 space-y-3 text-left">
				<div>
					<p class="text-xs text-text-muted mb-1">{t('setup.complete_offline_network_label')}</p>
					<p class="selectable text-base font-semibold text-text break-all">{recoverySsid}</p>
				</div>
				<div>
					<p class="text-xs text-text-muted mb-1">{t('setup.complete_offline_password_label')}</p>
					<div class="flex items-center gap-2">
						<p class="selectable text-base font-mono font-semibold text-text break-all flex-1">
							{showRecoveryPassword ? recoveryPassword : '•'.repeat(Math.max(recoveryPassword.length, 8))}
						</p>
						<button
							type="button"
							onclick={() => (showRecoveryPassword = !showRecoveryPassword)}
							aria-label={showRecoveryPassword ? t('setup.complete_offline_hide_password') : t('setup.complete_offline_show_password')}
							class="p-2 min-h-11 min-w-11 inline-flex items-center justify-center text-text-muted hover:text-text rounded-lg transition-colors shrink-0"
						>
							<Icon name={showRecoveryPassword ? 'eye-off' : 'eye'} size={18} />
						</button>
					</div>
				</div>
			</div>

			<!-- Write-it-down nudge — once the AP swaps the phone can't see this. -->
			<div class="w-full max-w-sm bg-surface-light rounded-xl p-3 flex items-start gap-2 text-left">
				<Icon name="help-circle" size={16} class="text-primary mt-0.5 shrink-0" strokeWidth={2} />
				<div>
					<p class="text-xs font-medium text-text">{t('setup.complete_offline_note_title')}</p>
					<p class="text-xs text-text-muted mt-0.5">{t('setup.complete_offline_note')}</p>
				</div>
			</div>
		{:else}
			<p class="text-xs text-amber-400 max-w-sm">{t('setup.complete_offline_credentials_missing')}</p>
		{/if}

		<!-- Internet-later note. -->
		<p class="text-xs text-text-muted max-w-sm">{t('setup.complete_offline_later')}</p>

		{#if offlineDone}
			<div class="flex items-center gap-2 text-green-400">
				<Icon name="check" size={18} strokeWidth={3} />
				<span class="text-sm font-medium">{t('setup.complete_success_toast')}</span>
			</div>
		{:else}
			<button
				type="button"
				onclick={finishOffline}
				disabled={offlineFinishing}
				class="w-full max-w-sm py-3 bg-primary hover:bg-primary-light disabled:opacity-50 text-white rounded-lg font-medium transition-colors min-h-11 focus-visible:outline-2 focus-visible:outline-primary focus-visible:outline-offset-2"
			>
				{offlineFinishing ? t('setup.complete_offline_finishing') : t('setup.complete_offline_finish')}
			</button>
		{/if}

		{#if offlineError}
			<InlineError message={offlineError} />
		{/if}

	{:else if status === 'intro'}
		<!-- State 0: informed-consent intro — no auto-start, no spinner. -->
		<div class="w-20 h-20 rounded-full bg-primary/15 flex items-center justify-center">
			<Icon name="check" size={40} class="text-primary" strokeWidth={2.5} />
		</div>
		<div>
			<h2 class="text-xl font-bold text-text mb-2">{t('setup.complete_intro_title')}</h2>
			<p class="text-sm text-text-muted max-w-xs mx-auto">{t('setup.complete_intro_body')}</p>
		</div>
		<button
			type="button"
			onclick={startSwitch}
			disabled={starting}
			class="w-full max-w-xs py-3 bg-primary hover:bg-primary-light text-white rounded-lg font-medium transition-colors min-h-11 focus-visible:outline-2 focus-visible:outline-primary focus-visible:outline-offset-2"
		>
			{t('setup.complete_intro_start')}
		</button>

	{:else if status === 'failed'}
		<!-- State 2: test failed — retry or back to WiFi step -->
		<div class="w-20 h-20 rounded-full bg-red-500/15 flex items-center justify-center">
			<Icon name="alert-triangle" size={40} class="text-red-400" strokeWidth={2} />
		</div>
		<div>
			<h2 class="text-xl font-bold text-text mb-2">{t('setup.complete_test_failed_title')}</h2>
			<!-- If mapBackendError produced SSID-aware text, testError already
			     contains it. Fall back to the generic body only if no error at all. -->
			<p class="text-sm text-text-muted max-w-xs mx-auto">
				{testError ? testError : t('setup.complete_test_failed_body')}
			</p>
		</div>
		<div class="w-full max-w-xs flex flex-col gap-2">
			<button
				type="button"
				onclick={startSwitch}
				disabled={starting}
				class="w-full py-3 bg-primary hover:bg-primary-light text-white rounded-lg font-medium transition-colors min-h-11 focus-visible:outline-2 focus-visible:outline-primary focus-visible:outline-offset-2"
			>
				{t('setup.complete_retry')}
			</button>
			{#if onBackToWifi}
				<button
					type="button"
					onclick={onBackToWifi}
					class="w-full py-3 bg-surface-light hover:bg-surface-lighter text-text-muted rounded-lg text-sm font-medium transition-colors min-h-11 focus-visible:outline-2 focus-visible:outline-primary focus-visible:outline-offset-2"
				>
					{t('setup.complete_back_to_wifi')}
				</button>
			{/if}
		</div>

	{:else}
		<!-- The box has left this network: nothing here can update any more. -->
		<div class="w-16 h-16 rounded-full bg-primary/15 flex items-center justify-center">
			<Icon name="speaker" size={32} class="text-primary" strokeWidth={2} />
		</div>
		<div>
			<h2 class="text-2xl font-bold text-text mb-2">{t('setup.complete_listen_title')}</h2>
			<p class="text-base text-text max-w-xs mx-auto">{t('setup.complete_listen_body')}</p>
		</div>

		<ol class="w-full max-w-sm bg-surface-light rounded-xl p-4 text-left space-y-2 text-sm text-text">
			{#each [
				t('setup.complete_listen_step1'),
				wifiName ? t('setup.complete_listen_step2', { ssid: wifiName }) : t('setup.complete_listen_step2_generic'),
				t('setup.complete_listen_step3')
			] as step, i}
				<li class="flex gap-3">
					<span class="shrink-0 w-6 h-6 rounded-full bg-primary/20 text-primary font-semibold text-xs flex items-center justify-center">{i + 1}</span>
					<span>{step}</span>
				</li>
			{/each}
		</ol>

		<p class="text-sm text-text max-w-sm">{t('setup.complete_listen_failed')}</p>

		{#if isIos}
			<a
				href="App-prefs:root=WIFI"
				class="inline-flex items-center justify-center gap-2 py-2.5 px-4 bg-surface-light hover:bg-surface-lighter text-text-muted rounded-lg text-sm font-medium transition-colors min-h-11"
			>
				<Icon name="wifi" size={16} />
				{t('setup.complete_wifi_settings_button')}
			</a>
		{/if}

		<div class="flex flex-col items-center gap-3 w-full">
			<p class="text-xs text-text-muted max-w-xs">{t('setup.complete_listen_fallback')}</p>
			<a
				href={qrValue}
				class="w-full max-w-sm py-3 bg-surface-light hover:bg-surface-lighter text-text rounded-lg text-sm font-medium min-h-11"
			>
				{t('setup.complete_open_box')}
			</a>
			<QRCode
				value={qrValue}
				size={180}
				level="Q"
				ariaLabel={t('setup.complete_qr_label')}
				fallbackLabel={hostnameFull}
			/>
			<div class="text-xs text-text-muted">
				<span>{t('setup.complete_address')}:</span>
				<span class="text-primary font-medium">{ipAddress || hostnameFull}</span>
			</div>
			<p class="text-xs text-text-muted max-w-xs">{t('setup.complete_qr_hint')}</p>
			<p class="text-xs text-text-muted max-w-xs">{t('setup.complete_router_hint')}</p>
		</div>

		<!-- Hardware summary — collapsed by default to keep the finale emotional. -->
		<details class="w-full max-w-sm bg-surface-light rounded-xl">
			<summary class="cursor-pointer px-4 py-3 text-sm text-text-muted select-none list-none flex items-center justify-between">
				<span>{t('setup.complete_hardware_summary_toggle')}</span>
				<Icon name="chevron-down" size={16} />
			</summary>
			<div class="px-4 pb-3 space-y-2 text-sm text-left border-t border-surface-lighter pt-3">
				{#if hardware}
					{#if hardware.pi.model !== 'unknown'}
						<div class="flex justify-between">
							<span class="text-text-muted">{t('setup.pi_model')}</span>
							<span class="text-text">{hardware.pi.model}</span>
						</div>
					{/if}
					{#if hardware.audio.length > 0}
						<div class="flex justify-between">
							<span class="text-text-muted">{t('setup.audio_outputs')}</span>
							<span class="text-text">{hardware.audio.map(a => a.name).join(', ')}</span>
						</div>
					{/if}
					{#if hardware.rfid.reader !== 'none'}
						<div class="flex justify-between">
							<span class="text-text-muted">{t('setup.rfid_reader')}</span>
							<span class="text-text">{hardware.rfid.reader.toUpperCase()}</span>
						</div>
					{/if}
					{#if hardware.gyro_detected}
						<div class="flex justify-between">
							<span class="text-text-muted">{t('setup.gyro_sensor')}</span>
							<span class="text-text">{t('setup.detected')}</span>
						</div>
					{/if}
				{/if}
				{#if buttonCount > 0}
					<div class="flex justify-between">
						<span class="text-text-muted">{t('setup.step_buttons')}</span>
						<span class="text-text">{buttonLabels.join(', ')}</span>
					</div>
				{/if}
				{#if wifiStatus?.connected}
					<div class="flex justify-between">
						<span class="text-text-muted">{t('setup.step_wifi')}</span>
						<span class="text-text">&bdquo;{wifiStatus.ssid}&ldquo;</span>
					</div>
				{/if}
			</div>
		</details>
	{/if}

	{#if !isOffline && displayError && status !== 'failed'}
		<InlineError message={displayError} />
	{/if}
</div>
