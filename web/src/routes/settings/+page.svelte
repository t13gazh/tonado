<script lang="ts">
	import Slider from '$lib/components/ui/Slider.svelte';
	import { t } from '$lib/i18n';
	import { config, authApi, setupApi, type AuthStatus, ApiError } from '$lib/api';
	import { onMount } from 'svelte';
	import QRCode from 'qrcode';
	import HealthBanner from '$lib/components/HealthBanner.svelte';
	import BatteryIndicator from '$lib/components/BatteryIndicator.svelte';
	import InlineError from '$lib/components/InlineError.svelte';
	import Card from '$lib/components/ui/Card.svelte';
	import Button from '$lib/components/ui/Button.svelte';
	import Segmented from '$lib/components/ui/Segmented.svelte';
	import Toggle from '$lib/components/ui/Toggle.svelte';
	import TextField from '$lib/components/ui/TextField.svelte';
	import PinInput from '$lib/components/ui/PinInput.svelte';
	import LoginPinField from '$lib/components/LoginPinField.svelte';
	import Spinner from '$lib/components/Spinner.svelte';
	import { isBackendOffline, isGyroAvailable, getBattery } from '$lib/stores/health.svelte';
	import { addToast } from '$lib/stores/toast.svelte';
	import { copyText } from '$lib/utils/clipboard';

	let authStatus = $state<AuthStatus | null>(null);
	let allConfig = $state<Record<string, unknown>>({});
	let error = $state('');
	// A failed save is a blocking problem: the parent's change did not happen.
	// Unlike `error` above it is not cleared on a timer, only by a save that works.
	let saveError = $state('');
	// The last value the box confirmed, per key. A failed save puts the control
	// back to this instead of leaving it on a value nobody stored.
	const bestaetigt: Record<string, unknown> = {};
	let errorTimer: ReturnType<typeof setTimeout> | null = null;

	// PIN forms
	let parentPinValue = $state('');
	let expertPinValue = $state('');
	let loginPin = $state('');
	let loginError = $state('');
	let loginLoading = $state(false);
	let parentPinLoading = $state(false);
	let expertPinLoading = $state(false);

	// Settings values
	let maxVolume = $state(80);
	let startupVolume = $state(50);
	let sleepMinutes = $state(30);
	let sleepActive = $state(false);
	let sleepRemaining = $state(0);
	let idleMinutes = $state(0);
	let cardRemovePauses = $state(false);
	let gyroEnabled = $state(true);
	let gyroSensitivity = $state('normal');
	let batteryWarningSound = $state(false);
	const battery = $derived(getBattery());

	// WiFi rescue (auto-fallback AP)
	let wlanRescueEnabled = $state(true);
	let wlanRescueTimeoutSeconds = $state(300);
	let apCredentials = $state<{ ssid: string; password: string } | null>(null);
	let apQrDataUrl = $state('');
	let apPasswordCopied = $state(false);

	// Discrete interval presets (in seconds) — segmented control in UI
	const RESCUE_PRESETS = [
		{ seconds: 120, key: 'settings.wlan_rescue_interval_short' },
		{ seconds: 300, key: 'settings.wlan_rescue_interval_medium' },
		{ seconds: 600, key: 'settings.wlan_rescue_interval_long' },
		{ seconds: 1200, key: 'settings.wlan_rescue_interval_verylong' },
	] as const;

	onMount(async () => {
		await loadAll();
	});

	$effect(() => {
		if (error) {
			if (errorTimer) clearTimeout(errorTimer);
			errorTimer = setTimeout(() => { error = ''; }, 5000);
		}
	});

	async function loadAll() {
		try {
			[authStatus, allConfig] = await Promise.all([
				authApi.status(),
				config.getAll(),
			]);
			maxVolume = (allConfig['player.max_volume'] as number) ?? 80;
			startupVolume = (allConfig['player.startup_volume'] as number) ?? 50;
			idleMinutes = (allConfig['system.idle_shutdown_minutes'] as number) ?? 0;
			cardRemovePauses = (allConfig['card.remove_pauses'] as boolean) ?? false;
			gyroEnabled = (allConfig['gyro.enabled'] as boolean) ?? true;
			gyroSensitivity = (allConfig['gyro.sensitivity'] as string) ?? 'normal';
			batteryWarningSound = (allConfig['battery.warning_sound'] as boolean) ?? false;
			wlanRescueEnabled = (allConfig['wifi.auto_fallback_enabled'] as boolean) ?? true;
			wlanRescueTimeoutSeconds = (allConfig['wifi.fallback_timeout_seconds'] as number) ?? 300;
			// Seeded from the variables above, not from allConfig: a box that has never
			// stored a key answers without it, and bestaetigt[key] would be undefined.
			// A failed save then "restored" the value that just failed -- the slider kept
			// showing a limit the box does not have.
			bestaetigt['player.max_volume'] = maxVolume;
			bestaetigt['player.startup_volume'] = startupVolume;
			bestaetigt['system.idle_shutdown_minutes'] = idleMinutes;
			bestaetigt['card.remove_pauses'] = cardRemovePauses;
			bestaetigt['gyro.enabled'] = gyroEnabled;
			bestaetigt['gyro.sensitivity'] = gyroSensitivity;
			bestaetigt['battery.warning_sound'] = batteryWarningSound;
			bestaetigt['wizard.expert_mode'] = allConfig['wizard.expert_mode'] ?? false;

			// Credentials + QR are only reachable with a PARENT token
			if (authStatus?.authenticated) {
				try {
					apCredentials = await setupApi.portalCredentials();
					await regenerateQr();
				} catch {
					apCredentials = null;
					apQrDataUrl = '';
				}
			}

			const timer = await authApi.sleepTimer();
			sleepActive = timer.active;
			sleepRemaining = timer.remaining_seconds;
		} catch (e) {
			if (!isBackendOffline()) error = e instanceof ApiError ? e.userMessage : t('error.load_failed');
		}
	}

	async function login() {
		loginError = '';
		loginLoading = true;
		try {
			await authApi.login(loginPin);
			loginPin = '';
			await loadAll();
		} catch {
			loginError = t('settings.login_error');
		} finally {
			loginLoading = false;
		}
	}

	function logout() {
		authApi.logout();
		authStatus = null;
		loadAll();
	}

	/**
	 * Saves one setting and puts the control back when it fails.
	 *
	 * `restore` hands back the value the box still has. Reloading everything
	 * instead looked tidier but failed in the very case that matters: a save
	 * usually fails because the box is gone, and then the reload fails too,
	 * leaving the control showing a value nobody ever stored. The two WiFi
	 * handlers below had it right from the start.
	 *
	 * The message stays until a save works — a hint that fades after a few
	 * seconds is not enough for a change that did not happen.
	 *
	 * It also raises a notice, because the message itself sits at the top of a
	 * 700-line page: whoever changes the rescue WiFi near the bottom would see
	 * the control jump back with no reason in sight, and blame the switch
	 * rather than the box. Inline stays, so the reason is still there after the
	 * notice is gone.
	 */
	/** Resolves true only when this very call saved the value on the box. */
	async function saveSetting(key: string, value: unknown, restore?: () => void): Promise<boolean> {
		// Nichts zu tun, wenn genau das schon gespeichert oder gerade unterwegs
		// ist. Ein Schieberegler meldet den fertigen Wert zweimal — einmal als
		// `change`, einmal beim Loslassen —, und ein Tipp, der den Wert gar
		// nicht bewegt, meldete ihn ebenfalls. Gemessen: ein Zug schickte zwei
		// Anfragen und zwei „Gespeichert", ein Tipp ohne Bewegung eine.
		//
		// Der Vermerk muss VOR dem Warten stehen: beide Meldungen kommen an,
		// bevor die erste Antwort da ist. Bei einem Fehlschlag wird er wieder
		// zurückgenommen, damit ein zweiter Versuch mit demselben Wert durchgeht.
		const vorher = bestaetigt[key];
		if (vorher === value) return false;
		bestaetigt[key] = value;
		try {
			await config.set(key, value);
			saveError = '';
			addToast(t('settings.saved'), 'success');
			return true;
		} catch (e) {
			bestaetigt[key] = vorher;
			restore?.();
			saveError = e instanceof ApiError ? e.userMessage : t('error.save_failed');
			addToast(saveError, 'error');
			return false;
		}
	}

	async function regenerateQr() {
		if (!apCredentials) {
			apQrDataUrl = '';
			return;
		}
		// WIFI: URI scheme — modern phones scan this and offer to join directly.
		const escaped = (s: string) => s.replace(/([\\;,":])/g, '\\$1');
		const payload = `WIFI:T:WPA;S:${escaped(apCredentials.ssid)};P:${escaped(apCredentials.password)};;`;
		try {
			apQrDataUrl = await QRCode.toDataURL(payload, { margin: 1, width: 240 });
		} catch {
			apQrDataUrl = '';
		}
	}

	async function toggleWlanRescue(value: boolean) {
		const prev = wlanRescueEnabled;
		wlanRescueEnabled = value;
		try {
			await config.set('wifi.auto_fallback_enabled', value);
			saveError = '';
			if (value) {
				addToast(t('settings.saved'), 'success');
			} else {
				addToast(t('settings.wlan_rescue_off_warning'), 'info');
			}
		} catch (e) {
			wlanRescueEnabled = prev;
			saveError = e instanceof ApiError ? e.userMessage : t('error.save_failed');
		}
	}

	async function setWlanRescueInterval(seconds: number) {
		const prev = wlanRescueTimeoutSeconds;
		wlanRescueTimeoutSeconds = seconds;
		try {
			await config.set('wifi.fallback_timeout_seconds', seconds);
			saveError = '';
			addToast(t('settings.saved'), 'success');
		} catch (e) {
			wlanRescueTimeoutSeconds = prev;
			saveError = e instanceof ApiError ? e.userMessage : t('error.save_failed');
		}
	}

	// copyText, not navigator.clipboard directly: the box answers over plain
	// HTTP, where the modern clipboard API does not exist -- so on the very
	// device this button is for, it reported a failure every time.
	async function copyApPassword() {
		if (!apCredentials) return;
		if (await copyText(apCredentials.password)) {
			apPasswordCopied = true;
			addToast(t('settings.wlan_rescue_ap_copied'), 'success');
			setTimeout(() => { apPasswordCopied = false; }, 2000);
		} else {
			addToast(t('setup.recovery_copy_failed'), 'error');
		}
	}

	function escapeHtml(s: string): string {
		return s
			.replace(/&/g, '&amp;')
			.replace(/</g, '&lt;')
			.replace(/>/g, '&gt;')
			.replace(/"/g, '&quot;')
			.replace(/'/g, '&#39;');
	}

	function printApQr() {
		if (!apCredentials || !apQrDataUrl) return;
		// Open a minimal print-only window so the user can stick the QR on the fridge.
		// SSID is user-controlled (set in the setup wizard) and rendered into inline
		// HTML here — must be escaped to avoid stored XSS via a hostile SSID.
		const w = window.open('', '_blank', 'width=400,height=600');
		if (!w) return;
		const ssid = escapeHtml(apCredentials.ssid);
		const password = escapeHtml(apCredentials.password);
		const printTitle = escapeHtml(t('settings.wlan_rescue_print_title'));
		const printIntro = escapeHtml(t('settings.wlan_rescue_print_intro'));
		const networkLabel = escapeHtml(t('settings.wlan_rescue_ap_network'));
		const passwordLabel = escapeHtml(t('settings.wlan_rescue_ap_password'));
		w.document.write(`<!doctype html><html><head><title>${printTitle}</title>
			<style>
				body { font-family: system-ui, sans-serif; text-align: center; padding: 24px; color: #111; }
				h1 { font-size: 18px; margin-bottom: 8px; }
				p { font-size: 14px; color: #444; margin: 4px 0; }
				img { max-width: 100%; margin-top: 16px; }
				.creds { margin-top: 16px; font-family: monospace; font-size: 13px; }
			</style>
			</head><body>
			<h1>${printTitle}</h1>
			<p>${printIntro}</p>
			<div class="creds">
				<div>${networkLabel}: <strong>${ssid}</strong></div>
				<div>${passwordLabel}: <strong>${password}</strong></div>
			</div>
			<img src="${apQrDataUrl}" alt="QR" />
			<script>window.onload = () => { window.print(); };<\/script>
			</body></html>`);
		w.document.close();
	}

	// Determine current tier level: 0=open, 1=parent, 2=expert
	const currentTier = $derived.by(() => {
		if (!authStatus) return 0;
		if (!authStatus.parent_pin_set && !authStatus.expert_pin_set) return 2; // No PINs = full access
		if (!authStatus.authenticated) return 0;
		if (authStatus.tier === 'expert') return 2;
		// Parent gets full access when no expert PIN exists (otherwise can never set one)
		if (authStatus.tier === 'parent' && !authStatus.expert_pin_set) return 2;
		if (authStatus.tier === 'parent') return 1;
		return 0;
	});
	const isParent = $derived(currentTier >= 1);
	const isExpert = $derived(currentTier >= 2);

	// PIN can only be changed when: no PIN set yet (first time), or user is authenticated
	const canChangePin = $derived(
		authStatus !== null && (!authStatus.parent_pin_set || authStatus.authenticated)
	);

	async function setParentPin() {
		if (parentPinValue.length !== 4) return;
		parentPinLoading = true;
		try {
			await authApi.setPin('parent', parentPinValue);
			// Auto-login so the user isn't locked out after setting their first PIN
			try { await authApi.login(parentPinValue); } catch {}
			parentPinValue = '';
			await loadAll();
			addToast(t('settings.saved'), 'success');
		} catch (e) {
			error = t('settings.login_required_change');
		} finally {
			parentPinLoading = false;
		}
	}

	async function setExpertPin() {
		if (expertPinValue.length !== 4) return;
		expertPinLoading = true;
		try {
			await authApi.setPin('expert', expertPinValue);
			// Auto-login with the new expert PIN to stay at expert tier
			try { await authApi.login(expertPinValue); } catch {}
			expertPinValue = '';
			await loadAll();
			addToast(t('settings.saved'), 'success');
		} catch {
			error = t('settings.login_required_change');
		} finally {
			expertPinLoading = false;
		}
	}

	async function removeParentPin() {
		try {
			await authApi.removePin('parent');
			await loadAll();
			addToast(t('settings.saved'), 'success');
		} catch {
			error = t('settings.login_required_change');
		}
	}

	async function removeExpertPin() {
		try {
			await authApi.removePin('expert');
			await loadAll();
			addToast(t('settings.saved'), 'success');
		} catch {
			error = t('settings.login_required_change');
		}
	}

	async function startSleep() {
		try {
			await authApi.startSleepTimer(sleepMinutes);
			sleepActive = true;
			sleepRemaining = sleepMinutes * 60;
		} catch {
			error = t('error.sleep_start_failed');
		}
	}

	async function cancelSleep() {
		try {
			await authApi.cancelSleepTimer();
			sleepActive = false;
			sleepRemaining = 0;
		} catch {
			error = t('error.sleep_cancel_failed');
		}
	}
</script>

<div class="p-4">
	<h1 class="text-xl font-bold mb-4">{t('settings.title')}</h1>

	{#if error}
		<div class="mb-3">
			<InlineError message={error} />
		</div>
	{/if}

	{#if saveError}
		<div class="mb-3">
			<InlineError message={saveError} />
		</div>
	{/if}

	<!-- Login section -->
	{#if authStatus && (authStatus.parent_pin_set || authStatus.expert_pin_set) && !authStatus.authenticated}
		<div class="mb-4">
			<Card>
			<h2 class="text-sm font-semibold mb-3">{t('settings.login')}</h2>
			<div class="flex flex-col gap-4">
				<LoginPinField id="login-pin" bind:value={loginPin} error={loginError} onSubmit={login} />
				<Button full onclick={login} disabled={loginLoading || !loginPin}>
					{#if loginLoading}<Spinner size="sm" variant="light" />{/if}
					{t('settings.login')}
				</Button>
			</div>
			</Card>
		</div>
	{/if}

	{#if authStatus?.authenticated}
		<div class="flex items-center justify-between mb-4 px-1">
			<span class="text-xs text-text-muted">{t('settings.logged_in_as')} <span class="text-primary">{authStatus.tier === 'expert' ? t('settings.tier_expert') : authStatus.tier === 'parent' ? t('settings.tier_parent') : t('settings.tier_open')}</span></span>
			<Button variant="ghost" size="sm" onclick={logout}>{t('settings.logout')}</Button>
		</div>
	{/if}

	<div class="flex flex-col gap-4">
		<!-- Sleep timer (visible to everyone) -->
		<Card>
			<h2 class="text-sm font-semibold mb-3">{t('settings.sleep_timer')}</h2>
			{#if sleepActive}
				<div class="flex items-center justify-between">
					<span class="text-sm text-accent">{t('settings.sleep_active', { minutes: Math.ceil(sleepRemaining / 60) })}</span>
					<Button variant="ghost-danger" size="sm" onclick={cancelSleep}>{t('settings.sleep_cancel')}</Button>
				</div>
			{:else}
				<TextField
					id="sleep-minutes"
					type="number"
					label={t('settings.sleep_minutes')}
					bind:value={sleepMinutes}
					min="1"
					max="120"
				>
					{#snippet action()}
						<Button onclick={startSleep}>{t('settings.sleep_start')}</Button>
					{/snippet}
				</TextField>
			{/if}
		</Card>

		{#if isParent}
		<!-- Volume (parent+) -->
		<Card>
			<h2 class="text-sm font-semibold mb-3">{t('settings.max_volume')}</h2>
			<div class="flex items-center gap-3">
				<div class="flex-1">
				<Slider
					value={maxVolume}
					min={10}
					max={100}
					label={t('settings.max_volume')}
					onInput={(v) => (maxVolume = v)}
					onCommit={async () => {
						const gespeichert = await saveSetting('player.max_volume', maxVolume, () => (maxVolume = (bestaetigt['player.max_volume'] as number) ?? maxVolume));
						// The box lowers the stored start volume with the limit; mirror it, but only
						// once the box confirmed (the slider reports twice, the second call returns early).
						if (gespeichert && startupVolume > maxVolume) {
							startupVolume = maxVolume;
							bestaetigt['player.startup_volume'] = maxVolume;
						}
					}}
				/>
				</div>
				<span class="text-sm text-text-muted w-8 text-right tabular-nums">{maxVolume}</span>
			</div>

			<h2 class="text-sm font-semibold mt-4 mb-3">{t('settings.startup_volume')}</h2>
			<div class="flex items-center gap-3">
				<div class="flex-1">
				<Slider
					value={Math.min(startupVolume, maxVolume)}
					limit={maxVolume}
					describedBy="startup-volume-hint"
					label={t('settings.startup_volume')}
					onInput={(v) => (startupVolume = v)}
					onCommit={() => saveSetting('player.startup_volume', startupVolume, () => (startupVolume = (bestaetigt['player.startup_volume'] as number) ?? startupVolume))}
				/>
				</div>
				<span class="text-sm text-text-muted w-8 text-right tabular-nums">{Math.min(startupVolume, maxVolume)}</span>
			</div>
			<!-- Always there, empty without a limit: it appearing must not move the page. -->
			<p id="startup-volume-hint" class="h-4 text-xs text-text-muted">
				{#if maxVolume < 100}{t('settings.startup_volume_limit', { value: maxVolume })}{/if}
			</p>
		</Card>

		<!-- Card remove behavior (parent+) -->
		<Card>
			<h2 class="text-sm font-semibold mb-3">{t('settings.card_remove')}</h2>
			<Segmented
				label={t('settings.card_remove')}
				value={cardRemovePauses ? 'pause' : 'continue'}
				onChange={(next) => {
					const prev = cardRemovePauses;
					cardRemovePauses = next === 'pause';
					saveSetting('card.remove_pauses', cardRemovePauses, () => (cardRemovePauses = prev));
				}}
				options={[
					{ id: 'pause', label: t('settings.card_remove_pause') },
					{ id: 'continue', label: t('settings.card_remove_continue') },
				]}
			/>
		</Card>

		<!-- Gyro settings -->
		<Card>
			{#if isGyroAvailable() === false}
				<HealthBanner type="info" message={t('health.gyro_unavailable')} />
			{:else}
				<div class="flex items-center justify-between mb-3">
					<h2 class="text-sm font-semibold">{t('settings.gyro')}</h2>
					<Toggle
						label={t('settings.gyro')}
						checked={gyroEnabled}
						onChange={(next) => {
							const prev = gyroEnabled;
							gyroEnabled = next;
							saveSetting('gyro.enabled', next, () => (gyroEnabled = prev));
						}}
					/>
				</div>
				{#if gyroEnabled}
					<Segmented
						label={t('settings.gyro_sensitivity')}
						value={gyroSensitivity}
						onChange={(next) => {
							const prev = gyroSensitivity;
							gyroSensitivity = next;
							saveSetting('gyro.sensitivity', next, () => (gyroSensitivity = prev));
						}}
						options={[
							{ id: 'gentle', label: t('settings.gyro_gentle') },
							{ id: 'normal', label: t('settings.gyro_normal') },
							{ id: 'wild', label: t('settings.gyro_wild') },
						]}
					/>
				{/if}
			{/if}
		</Card>

		<!-- Battery (parent+, only with a battery board) -->
		{#if battery}
			<Card>
				<div class="flex items-center justify-between mb-2">
					<h2 class="text-sm font-semibold">{t('settings.battery')}</h2>
					<span class="flex items-center gap-2 text-sm text-text-muted tabular-nums">
						{battery.percent} %
						<BatteryIndicator {...battery} />
					</span>
				</div>
				<div class="flex items-center justify-between gap-3">
					<p class="text-xs text-text-muted">{t('settings.battery_warning_desc')}</p>
					<Toggle
						label={t('settings.battery_warning_sound')}
						checked={batteryWarningSound}
						onChange={(next) => {
							const prev = batteryWarningSound;
							batteryWarningSound = next;
							saveSetting('battery.warning_sound', next, () => (batteryWarningSound = prev));
						}}
					/>
				</div>
			</Card>
		{/if}

		<!-- WiFi rescue (parent+) — auto-fallback AP mode -->
		<Card>
			<div class="flex items-center justify-between mb-2">
				<h2 class="text-sm font-semibold">{t('settings.wlan_rescue_title')}</h2>
				<Toggle
					label={t('settings.wlan_rescue_title')}
					checked={wlanRescueEnabled}
					onChange={toggleWlanRescue}
				/>
			</div>
			<p class="text-xs text-text-muted mb-3">{t('settings.wlan_rescue_desc')}</p>

			{#if wlanRescueEnabled && apCredentials}
				<div class="bg-surface rounded-lg p-3 sm:p-4 mb-3">
					<div class="text-xs text-text-muted mb-3">{t('settings.wlan_rescue_ap_info')}</div>
					<div class="grid gap-4 sm:grid-cols-[1fr_auto] sm:items-center">
						<!-- Credentials left (mobile: top) -->
						<div class="flex flex-col gap-2 text-xs">
							<div class="flex flex-col gap-0.5">
								<span class="text-text-muted">{t('settings.wlan_rescue_ap_network')}</span>
								<span class="font-mono break-all">{apCredentials.ssid}</span>
							</div>
							<div class="flex flex-col gap-0.5">
								<span class="text-text-muted">{t('settings.wlan_rescue_ap_password')}</span>
								<div class="flex items-center gap-2">
									<span class="font-mono break-all flex-1">{apCredentials.password}</span>
									<div class="shrink-0">
										<Button size="sm" onclick={copyApPassword}>
											{apPasswordCopied ? t('settings.wlan_rescue_ap_copied') : t('settings.wlan_rescue_ap_copy')}
										</Button>
									</div>
								</div>
							</div>
						</div>

						<!-- QR right (mobile: bottom) -->
						{#if apQrDataUrl}
							<div class="flex flex-col items-center gap-2 sm:items-end">
								<div class="p-2 bg-white rounded-xl shadow-sm">
									<img
										src={apQrDataUrl}
										alt={t('settings.wlan_rescue_qr_aria')}
										class="w-40 h-40 sm:w-44 sm:h-44 block"
									/>
								</div>
								<!-- Full width on a phone, content width from the tablet
								     breakpoint up. A boolean `full` cannot say that, so the
								     wrapper carries it -- placement is the caller's job. -->
								<div class="w-full sm:w-auto">
								<Button full onclick={printApQr} disabled={!apQrDataUrl}>
									<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
										<polyline points="6 9 6 2 18 2 18 9"/>
										<path d="M6 18H4a2 2 0 0 1-2-2v-5a2 2 0 0 1 2-2h16a2 2 0 0 1 2 2v5a2 2 0 0 1-2 2h-2"/>
										<rect x="6" y="14" width="12" height="8"/>
									</svg>
									{t('settings.wlan_rescue_ap_qr_print')}
								</Button>
								</div>
							</div>
						{/if}
					</div>
				</div>
			{/if}

			{#if wlanRescueEnabled}
				<div class="flex items-center gap-2 mb-1">
					<span class="text-xs text-text-muted">{t('settings.wlan_rescue_interval')}</span>
				</div>
				<Segmented
					label={t('settings.wlan_rescue_interval')}
					value={String(wlanRescueTimeoutSeconds)}
					onChange={(next) => setWlanRescueInterval(Number(next))}
					options={RESCUE_PRESETS.map((preset) => ({ id: String(preset.seconds), label: t(preset.key) }))}
				/>
			{/if}
		</Card>

		<!-- PIN management: parent sees own PIN, expert sees both -->
		<Card>
			{#if !canChangePin}
				<p class="text-xs text-text-muted">{t('settings.login_required_pin')}</p>
			{:else}
				<!-- The wizard's four boxes, here too (PO, 2026-12-18). -->
				<p class="text-xs text-text-muted mb-2">{t('settings.pin_parent')}</p>
				<PinInput
					id="parent-pin"
					label={t('settings.pin_parent')}
					bind:value={parentPinValue}
					disabled={parentPinLoading}
					describedBy="parent-pin-hint"
					onSubmit={setParentPin}
				/>
				<p id="parent-pin-hint" class="text-xs text-text-muted mt-2 text-center">
					{authStatus?.parent_pin_set ? t('settings.pin_active') : t('settings.pin_not_set')}
				</p>
				<div class="flex gap-2 justify-center mt-3">
					<Button onclick={setParentPin} disabled={parentPinValue.length !== 4 || parentPinLoading}>
						{#if parentPinLoading}<Spinner size="sm" variant="light" />{/if}
						{t('settings.pin_set')}
					</Button>
					{#if authStatus?.parent_pin_set}
						<Button variant="danger-soft" onclick={removeParentPin}>
							{t('settings.pin_remove')}
						</Button>
					{/if}
				</div>

			{#if isExpert}
			<div class="mt-4">
				<p class="text-xs text-text-muted mb-2">{t('settings.pin_expert')}</p>
				<PinInput
					id="expert-pin"
					label={t('settings.pin_expert')}
					bind:value={expertPinValue}
					disabled={expertPinLoading}
					describedBy="expert-pin-hint"
					onSubmit={setExpertPin}
				/>
				<p id="expert-pin-hint" class="text-xs text-text-muted mt-2 text-center">
					{authStatus?.expert_pin_set ? t('settings.pin_active') : t('settings.pin_not_set')}
				</p>
				<div class="flex gap-2 justify-center mt-3">
					<Button onclick={setExpertPin} disabled={expertPinValue.length !== 4 || expertPinLoading}>
						{#if expertPinLoading}<Spinner size="sm" variant="light" />{/if}
						{t('settings.pin_set')}
					</Button>
					{#if authStatus?.expert_pin_set}
						<Button variant="danger-soft" onclick={removeExpertPin}>
							{t('settings.pin_remove')}
						</Button>
					{/if}
				</div>
			</div>
			{/if}
			{/if}
		</Card>

		{/if}

		{#if isExpert}
		<!-- Idle shutdown (expert) -->
		<Card>
			<h2 class="text-sm font-semibold mb-3">{t('settings.idle_shutdown')}</h2>
			<select
				aria-label={t('settings.idle_shutdown')}
				bind:value={idleMinutes}
				onchange={() => saveSetting('system.idle_shutdown_minutes', idleMinutes, () => (idleMinutes = (bestaetigt['system.idle_shutdown_minutes'] as number) ?? idleMinutes))}
				class="w-full px-3 py-2 bg-surface border border-surface-lighter rounded-lg text-text text-sm focus:outline-none focus:border-primary"
			>
				<option value={0}>{t('settings.idle_off')}</option>
				<option value={15}>{t('settings.idle_minutes', { minutes: 15 })}</option>
				<option value={30}>{t('settings.idle_minutes', { minutes: 30 })}</option>
				<option value={60}>{t('settings.idle_minutes', { minutes: 60 })}</option>
			</select>
		</Card>
		<!-- Expert mode toggle -->
		<Card>
			<div class="flex items-center justify-between">
				<div>
					<h2 class="text-sm font-semibold">{t('settings.expert_mode')}</h2>
					<p class="text-xs text-text-muted mt-0.5">{t('settings.expert_mode_desc')}</p>
				</div>
				<Toggle
					label={t('settings.expert_mode')}
					checked={(allConfig['wizard.expert_mode'] ?? false) as boolean}
					onChange={(next) => {
						const prev = (allConfig['wizard.expert_mode'] ?? false) as boolean;
						allConfig['wizard.expert_mode'] = next;
						saveSetting('wizard.expert_mode', next, () => (allConfig['wizard.expert_mode'] = prev));
					}}
				/>
			</div>
		</Card>

		<!-- System link.
		     Kein <Card>: das hier ist ein Link auf eine Unterseite, keine Sektion.
		     Es braucht Hover-Farbe und Anklickbarkeit, die eine Karte nicht
		     mitbringen soll. -->
		<a
			href="/settings/system"
			class="flex items-center justify-between bg-surface-light rounded-xl p-4 hover:bg-surface-lighter transition-colors"
		>
			<div>
				<h2 class="text-sm font-semibold">{t('system.title')}</h2>
				<p class="text-xs text-text-muted mt-0.5">{t('settings.system_desc')}</p>
			</div>
			<svg class="w-5 h-5 text-text-muted" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
				<path d="M9 18l6-6-6-6"/>
			</svg>
		</a>
		{/if}
	</div>
</div>
