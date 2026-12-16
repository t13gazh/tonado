<script lang="ts">
	import { t } from '$lib/i18n';
	import { ApiError, setupApi, systemApi, config, buttonsApi, cards, type HardwareDetection, type WifiStatus, type SystemInfoData, type ContentType } from '$lib/api';
	import { goto } from '$app/navigation';
	import { onMount, tick } from 'svelte';
	import HealthBanner from '$lib/components/HealthBanner.svelte';
	import { isBackendOffline } from '$lib/stores/health.svelte';
	import HardwareStep from '$lib/components/setup/HardwareStep.svelte';
	import WifiStep from '$lib/components/setup/WifiStep.svelte';
	import AudioStep from '$lib/components/setup/AudioStep.svelte';
	import ButtonsStep from '$lib/components/setup/ButtonsStep.svelte';
	import CardStep from '$lib/components/setup/CardStep.svelte';
	import PinStep from '$lib/components/setup/PinStep.svelte';
	import RecoveryWifiStep from '$lib/components/setup/RecoveryWifiStep.svelte';
	import CompleteStep from '$lib/components/setup/CompleteStep.svelte';
	import HardwareDoneStep from '$lib/components/setup/HardwareDoneStep.svelte';
	import HelpSheet from '$lib/components/HelpSheet.svelte';
	import Icon from '$lib/components/Icon.svelte';
	import { getHelpEntry, type HelpEntry } from '$lib/help/entries';
	import type { CardStepType } from '$lib/components/setup/CardStep.svelte';
	import type { ButtonStepType } from '$lib/components/setup/ButtonsStep.svelte';

	type WizardStep = 'hardware' | 'wifi' | 'audio' | 'buttons' | 'card' | 'pin' | 'recovery' | 'complete';

	const FULL_STEPS: WizardStep[] = ['hardware', 'wifi', 'audio', 'buttons', 'card', 'pin', 'recovery', 'complete'];
	// Short flow on a finished box: WLAN, PIN and recovery network already exist.
	const HARDWARE_STEPS: WizardStep[] = ['hardware', 'audio', 'buttons', 'card', 'complete'];
	let mode = $state<'full' | 'hardware'>('full');
	const STEPS = $derived(mode === 'hardware' ? HARDWARE_STEPS : FULL_STEPS);

	/** First step at or after `step` (in full order) that the current flow contains. */
	function resolveStep(step: WizardStep): WizardStep {
		const rest = FULL_STEPS.slice(FULL_STEPS.indexOf(step));
		return rest.find((s) => STEPS.includes(s)) ?? 'complete';
	}
	const STEP_LABELS: Record<WizardStep, () => string> = {
		hardware: () => t('setup.step_hardware'),
		wifi: () => t('setup.step_wifi'),
		audio: () => t('setup.step_audio'),
		buttons: () => t('setup.step_buttons'),
		card: () => t('setup.step_card'),
		pin: () => t('setup.step_pin'),
		recovery: () => t('setup.step_recovery'),
		complete: () => t('setup.step_done'),
	};

	let currentStep = $state<WizardStep>('hardware');
	let highestStep = $state(0);
	let error = $state('');

	// ─── Offline-first fork ────────────────────────────────────────────────
	// Chosen at the entry of the WiFi step. `online` → WifiStep scans + probes
	// the home WLAN; `offline` → skip scan/probe entirely, the box will open its
	// own secured recovery network at the end. `null` until the parent decides.
	let internetMode = $state<'online' | 'offline' | null>(null);
	// In offline mode the Recovery-WLAN step is load-bearing (its SSID+password
	// become the box's permanent network), so it must NOT be skippable. These
	// hold the persisted recovery credentials shown on the offline finish screen.
	let recoverySsid = $state('');
	let recoveryPassword = $state('');

	// Hardware
	let hardware = $state<HardwareDetection | null>(null);
	let detectingHardware = $state(false);
	let sysInfo = $state<SystemInfoData | null>(null);

	// WiFi
	let wifiStatus = $state<WifiStatus | null>(null);
	// Credentials captured from WifiStep for the final WiFi switch in CompleteStep.
	// Kept in memory only — never persisted on the client.
	let capturedWifiSsid = $state('');
	let capturedWifiPassword = $state('');

	// Audio (hardware-detected outputs, not MPD outputs)
	let hardwareAudio = $state<import('$lib/api').HardwareAudioOutput[]>([]);
	let selectedAudioDevice = $state<string | null>(null);

	// Buttons
	let buttonStep = $state<ButtonStepType>('idle');
	let freeGpios = $state<number[]>([]);
	let buttonStepRef: ButtonsStep;
	let savedButtonLabels = $state<string[]>([]);

	// Buttons (page-level state for re-run awareness)
	let hasExistingButtons = $state(false);

	// Card
	let cardStep = $state<CardStepType>('intro');
	let expertMode = $state(false);
	let cardStepRef: CardStep;
	let existingCardCount = $state(0);

	// PIN
	let pinSaved = $state(false);
	let pinStepRef: PinStep;

	// Recovery WiFi (notfall AP credentials parents can write down)
	let recoverySaved = $state(false);
	let recoveryStepRef: RecoveryWifiStep;

	const backendDown = $derived(isBackendOffline());
	const currentIdx = $derived(STEPS.indexOf(currentStep));
	const hasRfid = $derived(hardware ? hardware.rfid.reader !== 'none' : false);

	// Help-sheet state — bundled troubleshooting tips available offline.
	// PIN + complete deliberately have no entry (content too trivial / redundant).
	const STEP_HELP_KEY: Partial<Record<WizardStep, string>> = {
		hardware: 'hardware_incomplete',
		wifi: 'wifi_not_found',
		audio: 'no_sound',
		buttons: 'hardware_incomplete',
		card: 'figure_not_recognized',
	};
	let helpOpen = $state(false);
	let helpEntry = $state<HelpEntry | null>(null);
	const currentHelpKey = $derived(STEP_HELP_KEY[currentStep] ?? null);

	function openHelp() {
		if (!currentHelpKey) return;
		helpEntry = getHelpEntry(currentHelpKey);
		if (helpEntry) helpOpen = true;
	}

	onMount(async () => {
		try {
			const [status, info] = await Promise.all([
				setupApi.status(),
				systemApi.info().catch(() => null),
			]);
			sysInfo = info;
			if (status.is_complete) { goto('/'); return; }
			mode = status.mode;
			if (status.hardware) hardware = status.hardware;
			const stepMap: Record<string, WizardStep> = {
				not_started: 'hardware',
				hardware_detection: 'wifi',
				wifi_setup: 'audio',
				audio_setup: 'buttons',
				buttons_setup: 'card',
				first_card: 'pin',
				pin_setup: 'recovery',
				recovery_wifi: 'complete',
				completed: 'complete',
			};
			const full = stepMap[status.current_step];
			const mapped = full && resolveStep(full);
			if (!hardware) {
				try { hardware = (await setupApi.detectHardware()); } catch {}
			}
			if (mapped && status.current_step !== 'not_started') {
				highestStep = STEPS.indexOf(mapped);
				await goToStep(mapped);
			}
		} catch {
			currentStep = 'hardware';
		}
		try {
			const cfg = await config.getAll();
			expertMode = cfg['wizard.expert_mode'] === true;
		} catch {}
	});

	async function detectHardware() {
		detectingHardware = true; error = '';
		try {
			const [hw, info] = await Promise.all([
				setupApi.detectHardware(),
				systemApi.info().catch(() => null),
			]);
			hardware = hw;
			sysInfo = info;
		}
		catch (e) { if (!backendDown) error = e instanceof ApiError ? e.userMessage : t('setup.hardware_detect_failed'); }
		finally { detectingHardware = false; }
	}

	async function goToStep(step: WizardStep) {
		error = '';
		currentStep = step;
		const idx = STEPS.indexOf(step);
		if (idx > highestStep) highestStep = idx;
		if (step === 'hardware' && !hardware) await detectHardware();
		else if (step === 'wifi') { if (internetMode === 'online') await loadWifiStatus(); }
		else if (step === 'audio') await loadAudioOutputs();
		else if (step === 'buttons') { await loadFreeGpios(); await loadExistingButtons(); }
		else if (step === 'card') { cardStep = 'intro'; await loadExistingCards(); }
		else if (step === 'pin') pinSaved = false; // allow re-editing on re-entry
		else if (step === 'recovery') recoverySaved = false; // allow re-editing on re-entry
		else if (step === 'complete') {
			await loadSavedButtons();
			// Offline finish screen shows the recovery WLAN the box now opens.
			if (internetMode === 'offline') await loadRecoveryCredentials();
		}
	}

	async function nextStep() {
		if (backendDown) return;
		if (currentIdx < STEPS.length - 1) await goToStep(STEPS[currentIdx + 1]);
	}

	async function prevStep() {
		if (currentIdx > 0) await goToStep(STEPS[currentIdx - 1]);
	}

	function canClickStep(idx: number): boolean {
		if (idx > highestStep || backendDown) return false;
		// Offline mode: the recovery WLAN becomes the box's permanent network, so
		// the parent must not be able to jump straight to the finish via the step
		// indicator before those credentials are saved — that would skip the only
		// SAVE that makes the box reachable afterwards.
		if (internetMode === 'offline' && STEPS[idx] === 'complete' && !recoverySsid && !recoverySaved) {
			return false;
		}
		return true;
	}

	async function loadWifiStatus() {
		try { wifiStatus = await setupApi.wifiStatus(); } catch { wifiStatus = null; }
	}

	async function loadFreeGpios() {
		try { freeGpios = await buttonsApi.freeGpios(); } catch { freeGpios = []; }
	}

	async function loadExistingButtons() {
		await tick();
		if (buttonStepRef) await buttonStepRef.loadExisting();
		try {
			const cfg = await buttonsApi.getConfig();
			hasExistingButtons = cfg.length > 0;
		} catch { hasExistingButtons = false; }
	}

	const BUTTON_ACTION_LABELS: Record<string, string> = {
		volume_up: 'buttons.volume_up',
		volume_down: 'buttons.volume_down',
		play_pause: 'buttons.play_pause',
		next_track: 'buttons.next_track',
		previous_track: 'buttons.previous_track',
	};

	async function loadSavedButtons() {
		try {
			const cfg = await buttonsApi.getConfig();
			savedButtonLabels = cfg.map((b) => t(BUTTON_ACTION_LABELS[b.action] ?? b.action));
		} catch { savedButtonLabels = []; }
	}

	async function loadAudioOutputs() {
		try {
			// Use hardware-detected audio outputs instead of MPD outputs
			if (hardware?.audio && hardware.audio.length > 0) {
				hardwareAudio = hardware.audio;
			} else {
				// Fallback: re-detect hardware if audio info is missing
				const hw = await setupApi.detectHardware();
				hardware = hw;
				hardwareAudio = hw.audio ?? [];
			}
			// Pre-select recommended output, or first available
			const recommended = hardwareAudio.find((o) => o.recommended);
			if (recommended) selectedAudioDevice = recommended.device;
			else if (hardwareAudio.length > 0) selectedAudioDevice = hardwareAudio[0].device;
		} catch { hardwareAudio = []; }
	}

	async function loadRecoveryCredentials() {
		// In offline mode the recovery step was completed earlier, so the backend
		// returns the persisted SSID+password (credentials() does not regenerate
		// once a password exists). These are surfaced on the offline finish screen.
		try {
			const creds = await setupApi.recoveryWifiSuggestion();
			recoverySsid = creds.ssid;
			recoveryPassword = creds.password;
		} catch {
			recoverySsid = '';
			recoveryPassword = '';
		}
	}

	async function loadExistingCards() {
		try {
			const list = await cards.list();
			existingCardCount = list.length;
		} catch { existingCardCount = 0; }
	}

	function onError(msg: string) { error = msg; }
	function onClearError() { error = ''; }
</script>

<!-- h-full, not h-dvh: +layout.svelte already sizes to h-dvh AND adds the
	 notch inset. A second h-dvh here makes this box taller than the space
	 left over, which pushes the footer button off screen on notched phones. -->
<div class="flex flex-col h-full">
	<!-- Fixed header -->
	<div class="shrink-0 px-4 pt-4 pb-2 relative z-10">
		<h1 class="text-xl font-bold text-text text-center">{t('setup.title')}</h1>
		{#if currentHelpKey}
			<button
				type="button"
				onclick={openHelp}
				aria-label={t('help.open_aria')}
				class="absolute top-3 right-3 z-20 p-2 min-h-11 min-w-11 inline-flex items-center justify-center text-text-muted hover:text-text rounded-lg transition-colors focus-visible:outline-2 focus-visible:outline-primary focus-visible:outline-offset-2"
			>
				<Icon name="help-circle" size={20} />
			</button>
		{/if}
	</div>

	<!-- Step indicator (clickable) -->
	<div class="shrink-0 flex items-center gap-1.5 px-4 pb-3">
		{#each STEPS as step, i}
			{@const isActive = step === currentStep}
			{@const isCompleted = currentIdx > i}
			{@const clickable = canClickStep(i) && step !== currentStep}
			<button
				class="flex-1 flex flex-col items-center gap-1 {clickable ? 'cursor-pointer' : 'cursor-default'}"
				onclick={() => { if (clickable) goToStep(step); }}
				disabled={!clickable}
			>
				<div class="w-full h-1.5 rounded-full transition-colors {isActive ? 'bg-primary' : isCompleted ? 'bg-primary/60' : 'bg-surface-lighter'}"></div>
				<span class="text-[10px] transition-colors {isActive ? 'text-primary font-medium' : clickable ? 'text-text-muted hover:text-text' : 'text-text-muted'}">{STEP_LABELS[step]()}</span>
			</button>
		{/each}
	</div>

	<!-- Backend offline warning -->
	{#if backendDown}
		<div class="shrink-0 px-4 pb-2">
			<HealthBanner type="error" message={t('health.backend_offline')} />
		</div>
	{/if}

	<!-- Scrollable content area (centered) -->
	<div class="flex-1 overflow-y-auto px-4">
		<div class="flex flex-col min-h-full justify-center py-4">

		{#if currentStep === 'hardware'}
			<HardwareStep
				{hardware} {sysInfo} {detectingHardware} {error} {backendDown}
				onHardwareDetected={(hw, info) => { hardware = hw; sysInfo = info; }}
				{onError}
			/>
		{:else if currentStep === 'wifi'}
			{#if internetMode === null}
				<!-- Offline-first fork: two equally-weighted choices. -->
				<div class="flex flex-col gap-4">
					<div class="text-center">
						<h2 class="text-lg font-semibold text-text">{t('setup.internet_choice_title')}</h2>
						<p class="text-sm text-text-muted mt-1">{t('setup.internet_choice_desc')}</p>
					</div>
					<button
						type="button"
						onclick={() => { internetMode = 'online'; onClearError(); }}
						class="w-full text-left bg-surface-light hover:bg-surface-lighter rounded-2xl p-5 flex items-start gap-3 transition-colors focus-visible:outline-2 focus-visible:outline-primary focus-visible:outline-offset-2"
					>
						<div class="w-10 h-10 rounded-full bg-primary/15 flex items-center justify-center shrink-0">
							<Icon name="wifi" size={22} class="text-primary" strokeWidth={2} />
						</div>
						<div>
							<p class="text-base font-semibold text-text">{t('setup.internet_online_title')}</p>
							<p class="text-sm text-text-muted mt-0.5">{t('setup.internet_online_desc')}</p>
						</div>
					</button>
					<button
						type="button"
						onclick={() => { internetMode = 'offline'; onClearError(); }}
						class="w-full text-left bg-surface-light hover:bg-surface-lighter rounded-2xl p-5 flex items-start gap-3 transition-colors focus-visible:outline-2 focus-visible:outline-primary focus-visible:outline-offset-2"
					>
						<div class="w-10 h-10 rounded-full bg-primary/15 flex items-center justify-center shrink-0">
							<Icon name="music" size={22} class="text-primary" strokeWidth={2} />
						</div>
						<div>
							<p class="text-base font-semibold text-text">{t('setup.internet_offline_title')}</p>
							<p class="text-sm text-text-muted mt-0.5">{t('setup.internet_offline_desc')}</p>
						</div>
					</button>
				</div>
			{:else if internetMode === 'online'}
				<WifiStep
					{wifiStatus} {error}
					{onError}
					onWifiStatusChange={(status) => { wifiStatus = status; }}
					onCredentialsCaptured={(ssid, password) => { capturedWifiSsid = ssid; capturedWifiPassword = password; }}
					onSubmit={() => { if (capturedWifiSsid) void nextStep(); }}
				/>
			{:else}
				<!-- Offline chosen: short confirmation, the box stays internet-free. -->
				<div class="flex flex-col items-center gap-4 text-center">
					<div class="w-16 h-16 rounded-full bg-primary/15 flex items-center justify-center">
						<Icon name="music" size={32} class="text-primary" strokeWidth={2} />
					</div>
					<div>
						<h2 class="text-lg font-semibold text-text">{t('setup.internet_offline_title')}</h2>
						<p class="text-sm text-text-muted mt-1 max-w-xs">{t('setup.internet_offline_desc')}</p>
					</div>
					<button
						type="button"
						onclick={() => { internetMode = null; capturedWifiSsid = ''; capturedWifiPassword = ''; onClearError(); }}
						class="text-xs text-primary hover:text-primary-light transition-colors"
					>
						{t('setup.internet_change')}
					</button>
				</div>
			{/if}
		{:else if currentStep === 'audio'}
			<AudioStep
				{hardwareAudio} selectedDevice={selectedAudioDevice} {error}
				{onError}
				onAudioChange={(device) => { selectedAudioDevice = device; }}
			/>
		{:else if currentStep === 'buttons'}
			<ButtonsStep
				bind:this={buttonStepRef}
				bind:buttonStep
				{freeGpios} {error}
				{onError} {onClearError}
			/>
		{:else if currentStep === 'card'}
			<CardStep
				bind:this={cardStepRef}
				bind:cardStep
				{hasRfid} {expertMode} {existingCardCount} {error}
				{onError} {onClearError}
			/>
		{:else if currentStep === 'pin'}
			<PinStep
				bind:this={pinStepRef}
				bind:saved={pinSaved}
				{error}
				{onError}
				onSaved={async () => { await nextStep(); }}
			/>
		{:else if currentStep === 'recovery'}
			{#if internetMode === 'offline'}
				<!-- Offline mode: this WLAN is load-bearing — it becomes the box's
				     permanent network, the only way to reach it afterwards. -->
				<div class="mb-3 bg-primary/10 border border-primary/30 rounded-xl p-3 flex items-start gap-2">
					<Icon name="wifi" size={16} class="text-primary mt-0.5 shrink-0" strokeWidth={2} />
					<p class="text-xs text-text">{t('setup.recovery_offline_note')}</p>
				</div>
			{/if}
			<RecoveryWifiStep
				bind:this={recoveryStepRef}
				bind:saved={recoverySaved}
				{error}
				{onError}
				onSaved={async () => { await nextStep(); }}
			/>
		{:else if currentStep === 'complete'}
			{#if mode === 'hardware'}
				<HardwareDoneStep />
			{:else}
			<CompleteStep
				{hardware}
				{sysInfo}
				{wifiStatus}
				{internetMode}
				buttonCount={savedButtonLabels.length}
				buttonLabels={savedButtonLabels}
				{error}
				wifiSsid={capturedWifiSsid}
				wifiPassword={capturedWifiPassword}
				recoverySsid={recoverySsid}
				recoveryPassword={recoveryPassword}
				onBackToWifi={() => goToStep('wifi')}
			/>
			{/if}
		{/if}

		</div>
	</div>

	<!-- Fixed bottom navigation -->
	<div class="shrink-0 px-4 py-3 border-t border-surface-lighter bg-surface">
		{#if currentStep === 'hardware'}
			{#if !detectingHardware}
				<button onclick={nextStep} disabled={backendDown}
					class="w-full py-3 bg-primary hover:bg-primary-light disabled:opacity-40 disabled:cursor-not-allowed text-white rounded-lg font-medium transition-colors">
					{t('setup.next')}
				</button>
			{/if}

		{:else if currentStep === 'wifi'}
			<div class="flex gap-3">
				<button onclick={() => { if (internetMode === 'online') { internetMode = null; capturedWifiSsid = ''; capturedWifiPassword = ''; onClearError(); } else { prevStep(); } }}
					class="py-3 px-5 bg-surface-light hover:bg-surface-lighter text-text-muted rounded-lg text-sm font-medium transition-colors">
					{t('general.back')}
				</button>
				<button onclick={nextStep} disabled={backendDown || internetMode === null || (internetMode === 'online' && !capturedWifiSsid)}
					class="flex-1 py-3 bg-primary hover:bg-primary-light disabled:opacity-40 disabled:cursor-not-allowed text-white rounded-lg font-medium transition-colors">
					{t('setup.next')}
				</button>
			</div>

		{:else if currentStep === 'audio'}
			<div class="flex gap-3">
				<button onclick={prevStep}
					class="py-3 px-5 bg-surface-light hover:bg-surface-lighter text-text-muted rounded-lg text-sm font-medium transition-colors">
					{t('general.back')}
				</button>
				<button onclick={nextStep} disabled={backendDown}
					class="flex-1 py-3 bg-primary hover:bg-primary-light disabled:opacity-40 disabled:cursor-not-allowed text-white rounded-lg font-medium transition-colors">
					{t('setup.next')}
				</button>
			</div>

		{:else if currentStep === 'buttons'}
			{#if buttonStep === 'idle'}
				<div class="flex flex-col gap-2">
					{#if freeGpios.length > 0}
						<button onclick={() => buttonStepRef.startSelect()} disabled={backendDown}
							class="w-full py-3 {hasExistingButtons ? 'bg-surface-light hover:bg-surface-lighter text-text-muted' : 'bg-primary hover:bg-primary-light text-white'} disabled:opacity-40 disabled:cursor-not-allowed rounded-lg font-medium transition-colors">
							{hasExistingButtons ? t('buttons.rescan') : t('buttons.setup')}
						</button>
					{/if}
					<div class="flex gap-3">
						<button onclick={prevStep}
							class="py-3 px-5 bg-surface-light hover:bg-surface-lighter text-text-muted rounded-lg text-sm font-medium transition-colors">
							{t('general.back')}
						</button>
						<button onclick={nextStep}
							class="flex-1 py-3 {hasExistingButtons ? 'bg-primary hover:bg-primary-light text-white' : freeGpios.length > 0 ? 'bg-surface-light hover:bg-surface-lighter text-text-muted' : 'bg-primary hover:bg-primary-light text-white'} rounded-lg font-medium transition-colors">
							{hasExistingButtons ? t('setup.next') : t('buttons.skip')}
						</button>
					</div>
				</div>
			{:else if buttonStep === 'select'}
				<div class="flex gap-3">
					<button onclick={() => buttonStepRef.cancelScan()}
						class="py-3 px-5 bg-surface-light hover:bg-surface-lighter text-text-muted rounded-lg text-sm font-medium transition-colors">
						{t('general.back')}
					</button>
					<button onclick={() => buttonStepRef.startScan()} disabled={backendDown}
						class="flex-1 py-3 bg-primary hover:bg-primary-light disabled:opacity-40 disabled:cursor-not-allowed text-white rounded-lg font-medium transition-colors">
						{t('buttons.start_scan')}
					</button>
				</div>
			{:else if buttonStep === 'scanning'}
				<div class="flex gap-3">
					<button onclick={() => buttonStepRef.cancelScan()}
						class="py-3 px-5 bg-surface-light hover:bg-surface-lighter text-text-muted rounded-lg text-sm font-medium transition-colors">
						{t('general.cancel')}
					</button>
					{#if !error && buttonStepRef?.canSkipCurrent()}
						<button onclick={() => buttonStepRef.skipCurrent()}
							class="flex-1 py-3 bg-surface-light hover:bg-surface-lighter text-text-muted rounded-lg text-sm font-medium transition-colors">
							{t('setup.skip')}
						</button>
					{/if}
				</div>
			{:else if buttonStep === 'done'}
				<div class="flex gap-3">
					<button onclick={() => buttonStepRef.cancelScan()}
						class="py-3 px-5 bg-surface-light hover:bg-surface-lighter text-text-muted rounded-lg text-sm font-medium transition-colors">
						{t('general.back')}
					</button>
					<button onclick={async () => { if (buttonStepRef.isDirty()) await buttonStepRef.save(); await nextStep(); }} disabled={backendDown}
						class="flex-1 py-3 bg-primary hover:bg-primary-light disabled:opacity-40 disabled:cursor-not-allowed text-white rounded-lg font-medium transition-colors">
						{t('setup.next')}
					</button>
				</div>
			{:else if buttonStep === 'testing'}
				<button onclick={() => buttonStepRef.stopTest()}
					class="w-full py-3 bg-surface-light hover:bg-surface-lighter text-text-muted rounded-lg text-sm font-medium transition-colors">
					{t('buttons.test_stop')}
				</button>
			{/if}

		{:else if currentStep === 'card'}
			{#if cardStep === 'intro'}
				<div class="flex flex-col gap-2">
					{#if hasRfid}
						<button onclick={() => cardStepRef.startCardScan()} disabled={backendDown}
							class="w-full py-3 {existingCardCount > 0 ? 'bg-surface-light hover:bg-surface-lighter text-text-muted' : 'bg-primary hover:bg-primary-light text-white'} disabled:opacity-40 disabled:cursor-not-allowed rounded-lg font-medium transition-colors">
							{existingCardCount > 0 ? t('setup.card_add_more') : t('setup.card_setup')}
						</button>
					{/if}
					<div class="flex gap-3">
						<button onclick={prevStep}
							class="py-3 px-5 bg-surface-light hover:bg-surface-lighter text-text-muted rounded-lg text-sm font-medium transition-colors">
							{t('general.back')}
						</button>
						<button onclick={async () => { try { await setupApi.firstCardDone(); } catch {} await nextStep(); }}
							class="flex-1 py-3 {hasRfid && existingCardCount === 0 ? 'bg-surface-light hover:bg-surface-lighter text-text-muted' : 'bg-primary hover:bg-primary-light text-white'} rounded-lg font-medium transition-colors">
							{hasRfid && existingCardCount === 0 ? t('setup.card_skip') : t('setup.next')}
						</button>
					</div>
				</div>
			{:else if cardStep === 'scan'}
				<button onclick={() => cardStepRef.cancelScan()}
					class="w-full py-3 bg-surface-light hover:bg-surface-lighter text-text-muted rounded-lg text-sm font-medium transition-colors">
					{t('general.cancel')}
				</button>
			{:else if cardStep === 'content'}
				<div class="flex gap-3">
					<button onclick={() => { cardStep = 'intro'; }}
						class="py-3 px-5 bg-surface-light hover:bg-surface-lighter text-text-muted rounded-lg text-sm font-medium transition-colors">
						{t('general.back')}
					</button>
					<button onclick={() => cardStepRef.saveCard()} disabled={!cardStepRef?.canSave()}
						class="flex-1 py-3 bg-primary hover:bg-primary-light disabled:opacity-50 text-white rounded-lg font-medium transition-colors">
						{t('wizard.next')}
					</button>
				</div>
			{:else if cardStep === 'done'}
				<div class="flex flex-col gap-2">
					<button onclick={async () => { try { await setupApi.firstCardDone(); } catch {} await nextStep(); }}
						class="w-full py-3 bg-primary hover:bg-primary-light text-white rounded-lg font-medium transition-colors">
						{t('setup.next')}
					</button>
					<button onclick={() => { existingCardCount++; cardStepRef.resetForNewCard(); }}
						class="w-full py-2.5 bg-surface-light hover:bg-surface-lighter text-text-muted rounded-lg text-sm font-medium transition-colors">
						{t('card.add')}
					</button>
				</div>
			{/if}

		{:else if currentStep === 'pin'}
			<div class="flex gap-3">
				<button onclick={prevStep}
					class="py-3 px-5 bg-surface-light hover:bg-surface-lighter text-text-muted rounded-lg text-sm font-medium transition-colors">
					{t('general.back')}
				</button>
				<button onclick={async () => { if (pinSaved) { await nextStep(); } else { await pinStepRef.submit(); } }}
					disabled={backendDown}
					class="flex-1 py-3 bg-primary hover:bg-primary-light disabled:opacity-40 disabled:cursor-not-allowed text-white rounded-lg font-medium transition-colors">
					{pinSaved ? t('setup.next') : t('general.save')}
				</button>
			</div>

		{:else if currentStep === 'recovery'}
			<div class="flex gap-3">
				<button onclick={prevStep}
					class="py-3 px-5 bg-surface-light hover:bg-surface-lighter text-text-muted rounded-lg text-sm font-medium transition-colors">
					{t('general.back')}
				</button>
				<button onclick={async () => { if (recoverySaved) { await nextStep(); } else { await recoveryStepRef.submit(); } }}
					disabled={backendDown}
					class="flex-1 py-3 bg-primary hover:bg-primary-light disabled:opacity-40 disabled:cursor-not-allowed text-white rounded-lg font-medium transition-colors">
					{recoverySaved ? t('setup.next') : t('setup.recovery_save')}
				</button>
			</div>

		{:else if currentStep === 'complete'}
			<!-- CompleteStep drives its own finalisation flow (test-wifi →
			     poll → confirm-complete → redirect). Page-level nav only
			     offers a way back; the primary action lives inside the step. -->
			<div class="flex gap-3">
				<button onclick={prevStep}
					class="py-3 px-5 bg-surface-light hover:bg-surface-lighter text-text-muted rounded-lg text-sm font-medium transition-colors">
					{t('general.back')}
				</button>
			</div>
		{/if}
	</div>
</div>

<HelpSheet bind:open={helpOpen} entry={helpEntry} onClose={() => { helpOpen = false; }} />
