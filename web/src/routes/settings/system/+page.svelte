<script lang="ts">
	import { askConfirm } from '$lib/stores/confirm.svelte';
	import { t } from '$lib/i18n';
	import { systemApi, setupApi, config, ApiError, type SystemInfoData, type HardwareStatus, type SystemHealth } from '$lib/api';
	import { onMount, onDestroy } from 'svelte';
	import { goto } from '$app/navigation';
	import Spinner from '$lib/components/Spinner.svelte';
	import UpdateOverlay from '$lib/components/UpdateOverlay.svelte';
	import HealthBanner from '$lib/components/HealthBanner.svelte';
	import GyroCalibration from '$lib/components/GyroCalibration.svelte';
	import BusyOverlay from '$lib/components/BusyOverlay.svelte';
	import { getAuthTier, touchSession } from '$lib/stores/auth.svelte';
	import { addToast } from '$lib/stores/toast.svelte';
	import Button from '$lib/components/ui/Button.svelte';
	import Card from '$lib/components/ui/Card.svelte';

	const isExpert = $derived(getAuthTier() === 'expert');

	let info = $state<SystemInfoData | null>(null);
	let hardware = $state<HardwareStatus | null>(null);
	let healthData = $state<SystemHealth | null>(null);
	let updateStatus = $state<{ available: boolean; improvements: number; changelog?: string; current_version?: string; remote_version?: string; error?: string } | null>(null);
	type UpdatePhase =
		| 'idle'
		| 'applying'
		| 'restarting'
		| 'verifying'
		| 'success'
		| 'no_changes'
		| 'error';
	let updatePhase = $state<UpdatePhase>('idle');
	let updatePhaseError = $state<string>('');
	let updatedToVersion = $state<string>('');
	let updating = $state(false);
	let checking = $state(false);
	let loading = $state(true);
	let message = $state('');
	// The line carried failures in the same calm blue as a success. Colour is
	// not the only difference either: the banner brings its own icon and, for
	// an error, an assertive live region.
	let messageKind = $state<'info' | 'error'>('info');
	function setMessage(text: string, kind: 'info' | 'error' = 'info') {
		message = text;
		messageKind = kind;
	}
	let confirmShutdown = $state(false);
	let powerAction = $state<'restart' | 'reboot' | 'shutdown' | null>(null);
	let showGyroCalibration = $state(false);
	let gyroCalibrated = $state(false);
	// The hidden input behind the "Sicherung einspielen" button.
	let backupFileInput = $state<HTMLInputElement | null>(null);
	let importing = $state(false);

	// Guard against state updates after the component has unmounted. The update
	// flow polls asynchronously for several minutes — navigating away should
	// cancel both the poll loop and the success-dismiss setTimeout so we don't
	// mutate detached state.
	let componentAlive = true;
	let successDismissTimer: ReturnType<typeof setTimeout> | null = null;
	let noChangesDismissTimer: ReturnType<typeof setTimeout> | null = null;
	onDestroy(() => {
		componentAlive = false;
		if (successDismissTimer) clearTimeout(successDismissTimer);
		if (noChangesDismissTimer) clearTimeout(noChangesDismissTimer);
	});

	function stripMarkdown(s: string): string {
		// Release notes come through as a plain-text render, but older release
		// sections may still contain Markdown emphasis and link syntax. Strip
		// the common tokens so parents see clean prose, not stray asterisks.
		return s
			.replace(/\*\*([^*]+)\*\*/g, '$1')
			.replace(/\*([^*]+)\*/g, '$1')
			.replace(/\[([^\]]+)\]\([^)]+\)/g, '$1')
			.replace(/`([^`]+)`/g, '$1');
	}

	async function waitForServer(timeout = 180_000): Promise<boolean> {
		const start = Date.now();
		// The box keeps answering for a few seconds after accepting the command,
		// so an answer only means "back" once it has been silent in between.
		// Two misses in a row: a single lost request is not a box that went away.
		let misses = 0;
		let wentDown = false;
		while (Date.now() - start < timeout) {
			let up = false;
			try {
				up = (await fetch('/api/system/info', { signal: AbortSignal.timeout(3000) })).ok;
			} catch {
				// Not reachable
			}
			misses = up ? 0 : misses + 1;
			if (misses >= 2) wentDown = true;
			else if (up && wentDown) return true;
			await new Promise((r) => setTimeout(r, wentDown ? 2000 : 500));
		}
		return false;
	}

	// What the full-screen waiting state currently says. `null` means the page
	// is usable; anything else covers it, because the box is on its way out.
	let busy = $state<{ title: string; hint: string; tone: 'busy' | 'done' | 'error'; action?: () => void; actionLabel?: string } | null>(null);

	async function doPowerAction(action: 'restart' | 'reboot' | 'shutdown') {
		powerAction = action;
		busy = action === 'shutdown'
			? { title: t('system.busy_shutdown_title'), hint: t('system.busy_shutdown_hint'), tone: 'busy' }
			: { title: t('system.busy_restart_title'), hint: t('system.busy_restart_hint'), tone: 'busy' };
		try {
			if (action === 'restart') {
				await systemApi.restart();
				setMessage(t('system.restart_ok'));
			} else if (action === 'reboot') {
				await systemApi.reboot();
				setMessage(t('system.reboot_ok'));
			} else {
				await systemApi.shutdown();
				setMessage(t('system.shutdown_ok'));
				// Nothing comes back from a shutdown, so the screen stays on its
				// closing words instead of waiting for an answer that never comes.
				return;
			}
		} catch (e) {
			// The box answered and refused: nothing is going to restart.
			if (e instanceof ApiError && e.status >= 400 && e.status < 502 && e.status !== 408) {
				busy = null;
				powerAction = null;
				setMessage(e.userMessage, 'error');
				return;
			}
			// Request may fail if server dies before response — that's expected
			setMessage(action === 'restart' ? t('system.restart_ok') : t('system.reboot_ok'));
		}
		// Wait for server to come back, then reload
		const ok = await waitForServer();
		if (ok) {
			busy = { title: t('system.busy_back_title'), hint: '', tone: 'done' };
			window.location.reload();
		} else {
			setMessage(t('system.connection_lost'), 'error');
			powerAction = null;
			busy = {
				title: t('system.busy_lost_title'),
				hint: t('system.busy_lost_hint'),
				tone: 'error',
				actionLabel: t('system.busy_reload'),
				action: () => window.location.reload(),
			};
		}
	}

	onMount(async () => {
		try {
			const [infoData, hwData, hData] = await Promise.all([
				systemApi.info(),
				systemApi.hardware().catch(() => null),
				systemApi.health().catch(() => null),
			]);
			info = infoData;
			hardware = hwData;
			healthData = hData;
			try {
				const allConfig = await config.getAll();
				gyroCalibrated = (allConfig['gyro.calibrated'] as boolean) ?? false;
			} catch {}
		} catch {}
		loading = false;
	});

	function rfidLabel(reader: string): string {
		const labels: Record<string, string> = {
			rc522: 'RC522 (SPI)',
			pn532: 'PN532 (I2C)',
			usb: 'USB HID',
		};
		return labels[reader] ?? reader;
	}

	// Button health reports a status plus a detail line ("3 Tasten aktiv") — the
	// count only exists inside that text.
	// shortcut: count is read off the detail string; if the backend rewords it the
	// row degrades to a plain "Erkannt". Upgrade when health gains a count field.
	const buttonsStatus = $derived(healthData?.buttons?.status ?? null);
	const buttonsCount = $derived(Number(healthData?.buttons?.detail?.match(/^\d+/)?.[0] ?? 0));
	const buttonsLabel = $derived(
		buttonsStatus === 'connected'
			? buttonsCount > 0
				? t('system.hardware_buttons_count', { count: buttonsCount })
				: t('system.hardware_detected')
			: buttonsStatus === 'not_configured'
				? t('system.hardware_buttons_none')
				: t('system.hardware_buttons_unknown')
	);

	function formatUptime(seconds: number): string {
		const h = Math.floor(seconds / 3600);
		const m = Math.floor((seconds % 3600) / 60);
		return h > 0 ? t('system.uptime_hours', { h, m }) : t('system.uptime_minutes', { m });
	}

	async function checkUpdate() {
		// Skip while an apply-flow is active — otherwise a background poll could
		// race with the check and stomp on updateStatus mid-flight.
		if (updatePhase !== 'idle') return;
		checking = true;
		try {
			updateStatus = await systemApi.checkUpdate();
		} catch {
			updateStatus = { available: false, improvements: 0, error: t('system.connection_lost') };
		}
		checking = false;
	}

	async function pollForRestart(expectedVersion: string, timeoutMs = 120_000): Promise<void> {
		// After the apply response we expect the service to restart. While it is
		// away the info endpoint will time out or return 5xx — treat that as the
		// "restarting" phase. Once we get a clean response we check the version
		// string and transition to verifying → success.
		const start = Date.now();
		let sawOutage = false;
		while (componentAlive && Date.now() - start < timeoutMs) {
			touchSession();
			try {
				const res = await fetch('/api/system/info', {
					signal: AbortSignal.timeout(3000),
				});
				if (!componentAlive) return;
				if (res.ok) {
					if (sawOutage) {
						updatePhase = 'verifying';
					}
					const data = (await res.json()) as SystemInfoData;
					// Version match = success. If the backend did not restart at all
					// (edge case) we still wait for a potential delayed restart
					// until we see at least one outage.
					if (data.tonado_version === expectedVersion && sawOutage) {
						info = data;
						updatedToVersion = expectedVersion;
						updatePhase = 'success';
						// Show the success screen briefly, then load the new interface.
						// Track the timer so onDestroy can cancel it cleanly.
						successDismissTimer = setTimeout(() => {
							successDismissTimer = null;
							if (!componentAlive) return;
							void reloadFresh();
						}, 2500);
						return;
					}
					// Same version as before — keep polling, maybe restart pending.
					updatePhase = 'restarting';
				} else {
					sawOutage = true;
					updatePhase = 'restarting';
				}
			} catch {
				if (!componentAlive) return;
				sawOutage = true;
				updatePhase = 'restarting';
			}
			await new Promise((r) => setTimeout(r, 2000));
		}
		if (!componentAlive) return;
		// Timeout — inform the user but don't claim failure, the update itself
		// may have succeeded, just the verification timed out.
		updatePhase = 'error';
		updatePhaseError = t('system.update_timeout_hint');
	}

	async function applyUpdate() {
		updating = true;
		updatePhase = 'applying';
		updatePhaseError = '';
		setMessage('');
		const expectedVersion = updateStatus?.remote_version ?? '';
		touchSession();
		try {
			const result = await systemApi.applyUpdate();
			if (result.already_running) {
				// Another device runs the update: a notice, not a failure.
				updatePhase = 'idle';
				updating = false;
				addToast(result.error ?? '', 'info');
				return;
			}
			if (!result.success) {
				updatePhase = 'error';
				updatePhaseError = result.error ?? t('system.connection_lost');
				updating = false;
				return;
			}
			if (result.no_changes) {
				updatedToVersion = result.new_version ?? expectedVersion;
				updatePhase = 'no_changes';
				noChangesDismissTimer = setTimeout(() => {
					noChangesDismissTimer = null;
					if (!componentAlive) return;
					if (updatePhase === 'no_changes') {
						updatePhase = 'idle';
						updateStatus = null;
						updatedToVersion = '';
					}
				}, 3000);
				updating = false;
				return;
			}
			// Real update went through — backend is about to restart. Poll until
			// the service is back with the expected version.
			updatePhase = 'restarting';
			const targetVersion = result.new_version ?? expectedVersion;
			updating = false;
			await pollForRestart(targetVersion);
		} catch (e) {
			// No HTTP answer at all (0 = unreachable, 408 = timeout): the service
			// restarts itself before it can reply, which cuts this very request.
			// Not an error: wait for the box to come back with the new version.
			if (e instanceof ApiError && (e.status === 0 || e.status === 408)) {
				updatePhase = 'restarting';
				updating = false;
				await pollForRestart(expectedVersion);
				return;
			}
			updatePhase = 'error';
			// The app logs out after 5 idle minutes; a retry then arrives
			// without a token and is refused. That is not a lost connection.
			updatePhaseError =
				e instanceof ApiError && (e.status === 401 || e.status === 403)
					? t('system.update_needs_login')
					: t('system.connection_lost');
			updating = false;
		}
	}

	async function retryUpdate() {
		updatePhaseError = '';
		// If the previous apply actually succeeded and only the poll timed out,
		// checkUpdate will now report no pending commits. Treat that as success
		// instead of kicking off a fresh pip install on a half-applied state.
		const check = await systemApi.checkUpdate().catch(() => null);
		if (!componentAlive) return;
		if (check && check.available === false) {
			updatedToVersion = check.current_version ?? updatedToVersion;
			updatePhase = 'success';
			successDismissTimer = setTimeout(() => {
				successDismissTimer = null;
				if (!componentAlive) return;
				void reloadFresh();
			}, 2500);
			return;
		}
		updatePhase = 'idle';
		await applyUpdate();
	}

	// The service worker serves the cached app first. A plain reload right after
	// an update would show the old interface once, so wait (briefly) until the
	// new worker has taken over.
	async function reloadFresh() {
		try {
			const reg = await navigator.serviceWorker?.getRegistration();
			if (reg) {
				const taken = new Promise<void>((resolve) => {
					navigator.serviceWorker.addEventListener('controllerchange', () => resolve(), { once: true });
					setTimeout(resolve, 6000);
				});
				await reg.update();
				// Nothing new on its way: reload at once instead of waiting.
				if (reg.installing || reg.waiting) await taken;
			}
		} catch {
			// No worker support or offline: a plain reload is the best we can do.
		}
		window.location.reload();
	}

	async function restartWizard() {
		try {
			await setupApi.reset('hardware');
			goto('/setup');
		} catch (e) {
			// 403 = kein Experten-Tier — User braucht eine explizite Anleitung,
			// nicht die generische Fehlermeldung.
			if (e instanceof ApiError && e.status === 403) {
				setMessage(t('system.setup_wizard_needs_expert'), 'error');
			} else {
				setMessage(t('system.setup_wizard_error'), 'error');
			}
		}
	}

	async function handleBackupImport(e: Event) {
		const input = e.target as HTMLInputElement;
		const file = input.files?.[0];
		// Clear the picker either way, so picking the same file again still
		// fires a change event after a cancel or a failure. Before the
		// in-flight guard below, which would otherwise skip the clearing.
		input.value = '';
		if (!file || importing) return;

		// Restoring overwrites every figure assignment and setting there is.
		// It used to happen the instant a file was picked, with no way back.
		const ok = await askConfirm({
			title: t('system.backup_import_title'),
			body: t('system.backup_import_body'),
			confirmLabel: t('general.restore'),
			cancelLabel: t('general.cancel'),
			destructive: true,
		});
		if (!ok) return;

		// The same waiting state as restart and shut down (UI-GUIDELINES, the
		// BusyOverlay row): restoring rewrites every figure and every setting,
		// and the page behind it must not be touched while it runs. It also
		// closes the hole that a second click opened -- the button stayed live,
		// and picking the same file again restored twice.
		importing = true;
		busy = { title: t('system.busy_restore_title'), hint: t('system.busy_restore_hint'), tone: 'busy' };
		let failure = '';
		let done = '';
		try {
			const result = await systemApi.importBackup(file);
			if (result.imported) {
				done = t('system.backup_done', {
					cards: result.imported.cards,
					config: result.imported.config,
				});
				setMessage(done);
			} else {
				// A reply without `imported` means the server refused the file.
				failure = t('system.backup_import_failed');
			}
		} catch (err) {
			// userMessage, not message: on 400 both are the box's German
			// sentence, otherwise message is the raw text.
			failure =
				err instanceof ApiError && err.userMessage
					? err.userMessage
					: t('system.backup_import_failed');
		} finally {
			importing = false;
			// Success and failure both keep the full screen until the parent closes
			// it. A restore takes under a second, and the banner sits at the top of a
			// page they have scrolled past.
			if (failure) {
				setMessage(failure, 'error');
				busy = {
					title: t('system.busy_restore_failed'),
					hint: failure,
					tone: 'error',
					actionLabel: t('general.close'),
					action: () => (busy = null),
				};
			} else {
				busy = {
					title: t('system.busy_restore_done'),
					hint: done,
					tone: 'done',
					actionLabel: t('general.close'),
					action: () => (busy = null),
				};
			}
		}
	}
</script>

<div class="p-4">
	<div class="flex items-center gap-3 mb-4">
		<a href="/settings" class="p-2 text-text-muted hover:text-text">
			<svg class="w-5 h-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
				<path d="M19 12H5M12 19l-7-7 7-7"/>
			</svg>
		</a>
		<h1 class="text-xl font-bold">{t('system.title')}</h1>
	</div>

	<!-- Always in the page, like the band in the library: a live region that is
	     inserted together with its text is often not announced. Polite, because
	     the message follows an action the parent just triggered; that it failed
	     is carried by the colour and the icon. -->
	<div role="status" class="mb-3 empty:hidden empty:mb-0">
		{#if message}
			<HealthBanner type={messageKind} message={message} />
		{/if}
	</div>

	{#if loading}
		<div class="flex justify-center py-12">
			<Spinner />
		</div>
	{:else if info}
		<div class="flex flex-col gap-4">
			<!-- System info -->
			<Card title={t('system.info')}>
				<!-- gap-x-4 and right-aligned values: the Hardware card right below puts
				     its values on the right edge, and two tables under each other with
				     different alignment read as two unrelated things. -->
				<div class="grid grid-cols-2 gap-x-4 gap-y-2 text-sm">
					<span class="text-text-muted">{t('system.version')}</span>
					<span class="text-right">{info.tonado_version}</span>
					<span class="text-text-muted">{t('system.hostname')}</span>
					<span class="text-right">{info.hostname || '—'}</span>
					<span class="text-text-muted">{t('system.model')}</span>
					<span class="text-right">{info.pi_model || '—'}</span>
					<span class="text-text-muted">{t('system.ip')}</span>
					<span class="text-right">{info.ip_address || '—'}</span>
					<span class="text-text-muted">{t('system.uptime')}</span>
					<span class="text-right">{info.uptime_seconds ? formatUptime(info.uptime_seconds) : '—'}</span>
					<span class="text-text-muted">{t('system.cpu_temp')}</span>
					<span class="text-right">{info.cpu_temp ? `${info.cpu_temp.toFixed(1)} °C` : '—'}</span>
					<span class="text-text-muted">{t('system.ram')}</span>
					<span class="text-right">{info.ram_total_mb ? `${info.ram_used_mb} / ${info.ram_total_mb} MB` : '—'}</span>
					<span class="text-text-muted">{t('system.disk')}</span>
					<span class="text-right">{info.disk_total_gb ? `${info.disk_used_gb} / ${info.disk_total_gb} GB` : '—'}</span>
				</div>
			</Card>

			<!-- Health warnings -->
			{#if healthData}
				{@const warnings = [
					...(healthData.mpd.status !== 'connected' ? [{ type: 'error' as const, msg: t('health.mpd_disconnected') }] : []),
					...(healthData.audio.status === 'no_output' ? [{ type: 'warning' as const, msg: t('health.audio_no_output') }] : []),
					...(healthData.rfid.status !== 'connected' ? [{ type: 'info' as const, msg: t('health.rfid_unavailable') }] : []),
					...(healthData.gyro.status !== 'connected' ? [{ type: 'info' as const, msg: t('health.gyro_unavailable') }] : []),
					...(healthData.storage.status === 'critical' ? [{ type: 'error' as const, msg: t('health.storage_critical') }] : []),
					...(healthData.storage.status === 'low' ? [{ type: 'warning' as const, msg: t('health.storage_low', { free_mb: healthData.storage.free_mb ?? 0 }) }] : []),
				]}
				{#if warnings.length > 0}
					<div class="flex flex-col gap-2">
						{#each warnings as w}
							<HealthBanner type={w.type} message={w.msg} />
						{/each}
					</div>
				{/if}
			{/if}

			<!-- Hardware -->
			{#if hardware}
				<Card title={t('system.hardware')}>
					<div class="flex flex-col gap-2 text-sm">
						{#if hardware.pi.model !== 'unknown'}
							<div class="flex items-center justify-between">
								<span class="text-text-muted">{t('system.model')}</span>
								<span>{hardware.pi.model}{hardware.pi.ram_mb ? ` (${hardware.pi.ram_mb} MB)` : ''}</span>
							</div>
						{/if}

						<div class="flex items-center justify-between">
							<span class="text-text-muted">{t('system.hardware_rfid')}</span>
							<span class="flex items-center gap-1.5">
								<span class="w-2 h-2 rounded-full {hardware.rfid.reader !== 'none' ? 'bg-green-500' : 'bg-red-500'}"></span>
								{#if hardware.rfid.reader !== 'none'}
									{rfidLabel(hardware.rfid.reader)}
								{:else}
									{t('system.hardware_not_detected')}
								{/if}
							</span>
						</div>

						<div class="flex items-center justify-between">
							<span class="text-text-muted">{t('system.hardware_gyro')}</span>
							<span class="flex items-center gap-1.5">
								<span class="w-2 h-2 rounded-full {hardware.gyro_detected ? 'bg-green-500' : 'bg-red-500'}"></span>
								{hardware.gyro_detected ? t('system.hardware_detected') : t('system.hardware_not_detected')}
							</span>
						</div>

						<div class="flex items-center justify-between">
							<span class="text-text-muted">{t('system.hardware_buttons')}</span>
							<span class="flex items-center gap-1.5">
								<span
									class="w-2 h-2 rounded-full {buttonsStatus === 'connected'
										? 'bg-green-500'
										: 'bg-surface-lighter'}"
								></span>
								{buttonsLabel}
							</span>
						</div>

						<div class="flex items-start justify-between">
							<span class="text-text-muted">{t('system.hardware_audio')}</span>
							<div class="flex flex-col items-end gap-1">
								{#if hardware.audio.length > 0}
									{#each hardware.audio as output}
										<span class="flex items-center gap-1.5">
											{#if output.recommended}
												<span class="w-2 h-2 rounded-full bg-green-500"></span>
											{/if}
											{output.name}
										</span>
									{/each}
								{:else}
									<span class="flex items-center gap-1.5">
										<span class="w-2 h-2 rounded-full bg-red-500"></span>
										{t('system.hardware_not_detected')}
									</span>
								{/if}
							</div>
						</div>

						<div class="flex items-center justify-between">
							<span class="text-text-muted">{t('system.hardware_wifi')}</span>
							<span class="flex items-center gap-1.5">
								<span class="w-2 h-2 rounded-full {hardware.wifi.connected ? 'bg-green-500' : 'bg-red-500'}"></span>
								{#if hardware.wifi.connected}
									{hardware.wifi.ssid}{hardware.wifi.ip ? ` (${hardware.wifi.ip})` : ''}
								{:else}
									{t('system.hardware_not_connected')}
								{/if}
							</span>
						</div>

						{#if hardware.is_mock}
							<div class="text-xs text-text-muted/60 mt-1">{t('system.mock_hardware')}</div>
						{/if}
					</div>
				</Card>
			{/if}

			<!-- Update -->
			<Card title={t('system.update')}>
				{#if updatePhase === 'no_changes'}
					<div role="status" aria-live="polite" aria-atomic="true">
						<div class="min-h-[7rem] flex flex-col items-center justify-center gap-2 py-3">
							<svg class="w-10 h-10 text-text-muted" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
								<path d="M9 12l2 2 4-4" stroke-linecap="round" stroke-linejoin="round"/>
								<circle cx="12" cy="12" r="10"/>
							</svg>
							<p class="text-sm text-text-muted">{t('system.update_no_changes', { version: updatedToVersion || (info?.tonado_version ?? '?') })}</p>
						</div>
					</div>
				{:else if updatePhase !== 'idle'}
					<!-- The full-screen UpdateOverlay (end of page) shows the progress. -->
				{:else if updateStatus}
					{#if updateStatus.error}
						<p class="text-sm text-text-muted">{updateStatus.error}</p>
						<div class="mt-2">
							<Button full onclick={() => { updateStatus = null; }}>{t('system.update_check')}</Button>
						</div>
					{:else if updateStatus.available}
						<div class="space-y-3">
							<p class="text-sm text-accent">
								{updateStatus.remote_version
									? t('system.update_available_version', { version: updateStatus.remote_version })
									: t('system.update_available')}
							</p>
							{#if updateStatus.current_version && updateStatus.remote_version}
								<p class="text-xs text-text-muted">
									{updateStatus.current_version} → {updateStatus.remote_version}
								</p>
							{/if}
							{#if updateStatus.changelog}
								{#if updateStatus.improvements > 0}
									<p class="text-xs font-medium text-text">
										{updateStatus.improvements === 1
											? t('system.update_improvements_one')
											: t('system.update_improvements_many', { count: updateStatus.improvements })}
									</p>
								{/if}
								<div class="text-xs text-text bg-surface rounded-lg p-3 max-h-64 overflow-y-auto space-y-1">
									{#each updateStatus.changelog.split('\n') as line}
										{#if line.startsWith('### ')}
											<div class="font-semibold text-text mt-2 first:mt-0">{stripMarkdown(line.slice(4))}</div>
										{:else if line.startsWith('## ')}
											<div class="font-semibold text-text mt-2 first:mt-0">{stripMarkdown(line.slice(3))}</div>
										{:else if line.startsWith('- ')}
											<div class="text-text-muted pl-3 flex gap-2"><span aria-hidden="true">•</span><span>{stripMarkdown(line.slice(2))}</span></div>
										{:else if line.trim()}
											<div class="text-text-muted">{stripMarkdown(line)}</div>
										{/if}
									{/each}
								</div>
							{/if}
							<Button variant="accent" full onclick={applyUpdate} disabled={updating}>
								{t('system.update_apply')}
							</Button>
						</div>
					{:else}
						<p class="text-sm text-text-muted">{t('system.update_none')}</p>
					{/if}
				{:else}
					<Button full onclick={checkUpdate} disabled={checking}>
						{#if checking}
							<Spinner size="sm" variant="light" />
							{t('system.update_checking')}
						{:else}
							{t('system.update_check')}
						{/if}
					</Button>
				{/if}
			</Card>

			<!-- Backup -->
			<Card title={t('system.backup')}>
				<div class="flex gap-2">
					<div class="flex-1">
						<Button full onclick={() => systemApi.exportBackup()}>{t('system.backup_export')}</Button>
					</div>
					<!-- A file input cannot be a button, and a Button inside a <label>
					     swallows the click that would open the file dialog. So the input
					     stays hidden and the button opens it; that keeps both halves of
					     this pair the same button instead of one shared component and
					     one hand-written twin. -->
					<div class="flex-1">
						<Button full disabled={importing} onclick={() => backupFileInput?.click()}>
							{t('system.backup_import')}
						</Button>
					</div>
					<input
						bind:this={backupFileInput}
						type="file"
						accept=".json"
						class="hidden"
						aria-hidden="true"
						tabindex="-1"
						onchange={handleBackupImport}
					/>
				</div>
			</Card>

			<!-- Setup Wizard -->
			<Card title={t('system.setup_wizard')} description={t('system.setup_wizard_desc')}>
				{#if isExpert}
					<Button full onclick={restartWizard}>{t('system.setup_wizard_restart')}</Button>
				{:else}
					<div class="text-xs text-amber-500 mb-2">{t('system.setup_wizard_needs_expert')}</div>
					<Button variant="secondary" full href="/settings">{t('system.setup_wizard_login_hint')}</Button>
				{/if}
			</Card>


			<!-- Gyro Calibration -->
			{#if healthData?.gyro?.status === 'connected'}
				<Card>
					{#if showGyroCalibration}
						<GyroCalibration
							onDone={() => { showGyroCalibration = false; gyroCalibrated = true; setMessage(t('gyro.calibrated')); }}
							onCancel={() => { showGyroCalibration = false; }}
						/>
					{:else}
						<div class="flex items-center justify-between">
							<div>
								<h2 class="text-sm font-semibold">{t('gyro.calibrate')}</h2>
								<p class="text-xs text-text-muted mt-0.5">{t('gyro.calibrate_desc')}</p>
							</div>
							<span class="text-xs {gyroCalibrated ? 'text-green-500' : 'text-amber-500'}">
								{gyroCalibrated ? t('gyro.calibrated') : t('gyro.not_calibrated')}
							</span>
						</div>
						<div class="mt-3">
							<Button full onclick={() => { showGyroCalibration = true; }}>
								{t('gyro.start_button')}
							</Button>
						</div>
					{/if}
				</Card>
			{/if}

			<!-- Power -->
			<Card title={t('system.power')}>
				<div class="flex flex-col gap-2">
					<Button variant="secondary" full onclick={() => doPowerAction('restart')} disabled={!!powerAction}>
						{#if powerAction === 'restart'}
							<Spinner size="sm" /> {t('system.restart_ok')}
						{:else}
							{t('system.restart')}
						{/if}
					</Button>
					<Button variant="secondary" full onclick={() => doPowerAction('reboot')} disabled={!!powerAction}>
						{#if powerAction === 'reboot'}
							<Spinner size="sm" /> {t('system.reboot_ok')}
						{:else}
							{t('system.reboot')}
						{/if}
					</Button>
				</div>
				<div class="mt-4 pt-4 border-t border-surface-lighter">
					{#if confirmShutdown}
						<Button variant="danger" full onclick={() => { doPowerAction('shutdown'); confirmShutdown = false; }} disabled={!!powerAction}>
							{#if powerAction === 'shutdown'}
								<Spinner size="sm" variant="light" /> {t('system.shutdown_ok')}
							{:else}
								{t('system.confirm_shutdown')}
							{/if}
						</Button>
					{:else}
						<Button variant="danger-soft" full onclick={() => (confirmShutdown = true)} disabled={!!powerAction}>
							{t('system.shutdown')}
						</Button>
					{/if}
				</div>
			</Card>
		</div>
	{/if}
</div>

{#if updatePhase !== 'idle' && updatePhase !== 'no_changes'}
	<UpdateOverlay
		phase={updatePhase}
		error={updatePhaseError}
		fromVersion={updateStatus?.current_version ?? ''}
		toVersion={updatedToVersion || (updateStatus?.remote_version ?? '')}
		onreload={reloadFresh}
		onretry={retryUpdate}
	/>
{/if}

{#if busy}
	<BusyOverlay
		title={busy.title}
		hint={busy.hint}
		tone={busy.tone}
		actionLabel={busy.actionLabel ?? ''}
		onAction={busy.action}
	/>
{/if}
