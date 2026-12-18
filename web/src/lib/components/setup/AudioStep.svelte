<script lang="ts">
	import { t } from '$lib/i18n';
	import { ApiError, setupApi, player, type HardwareAudioOutput } from '$lib/api';
	import Icon from '$lib/components/Icon.svelte';
	import InlineError from '$lib/components/InlineError.svelte';

	interface Props {
		hardwareAudio: HardwareAudioOutput[];
		selectedDevice: string | null;
		error: string;
		onError: (msg: string) => void;
		onAudioChange: (device: string) => void;
	}

	let { hardwareAudio, selectedDevice, error, onError, onAudioChange }: Props = $props();

	let testing = $state(false);
	let testResult = $state<'success' | 'error' | null>(null);
	// Set when the backend reports the chosen output needs a reboot to take
	// effect (e.g. a DAC overlay activated for the first time). Used to soften
	// the "no sound on first test" surprise — never blocks progress.
	let requiresReboot = $state(false);

	// Set when the box explains the failure itself (409: music is playing).
	// A generic "did not work" there reads as a broken output.
	let testError = $state('');

	async function testAudio() {
		if (!selectedDevice) return;
		testing = true;
		testResult = null;
		testError = '';
		try {
			await setupApi.testAudio();
			testResult = 'success';
		} catch (err) {
			testResult = 'error';
			testError = err instanceof ApiError && err.status === 409 ? err.userMessage : '';
		} finally {
			testing = false;
			// Clear result after 3 seconds — a sentence takes longer to read.
			setTimeout(() => { testResult = null; testError = ''; }, testError ? 6000 : 3000);
		}
	}

	// An I2S DAC has no way to announce itself: its sound card only exists once
	// the overlay is live. Offer it by hand until a live I2S card shows up, so a
	// fresh image can ever switch it on (the backend maps "i2s" to the overlay).
	const outputs = $derived<HardwareAudioOutput[]>(
		hardwareAudio.some((o) => o.type === 'i2s')
			? hardwareAudio
			: [...hardwareAudio, { name: t('setup.audio_i2s_manual'), type: 'i2s', device: 'i2s', recommended: false }],
	);

	const TYPE_LABELS: Record<string, string> = {
		i2s: 'I2S DAC',
		hdmi: 'HDMI',
		usb: 'USB',
		analog: 'Analog',
		bluetooth: 'Bluetooth',
	};

	async function selectAudio(output: HardwareAudioOutput) {
		try {
			const result = await setupApi.setupAudio(output.device);
			requiresReboot = result.requires_reboot === true;

			// Enable the matching MPD output if possible, disable others (except "Browser")
			try {
				const mpdOutputs = await player.outputs();
				for (const mpd of mpdOutputs) {
					if (mpd.name === 'Browser') continue;
					// Enable the first non-Browser output when a hardware device is selected
					// MPD typically has one main output matching the hardware
					const shouldEnable = mpd.name !== 'Browser';
					if (shouldEnable && !mpd.enabled) await player.toggleOutput(mpd.id, true);
				}
			} catch {
				// MPD output toggle is best-effort during setup
			}

			onAudioChange(output.device);
		} catch (e) {
			onError(e instanceof ApiError ? e.userMessage : t('setup.audio_setup_failed'));
		}
	}
</script>

<div class="flex flex-col gap-4">
	<h2 class="text-lg font-semibold text-text text-center">{t('setup.audio_select')}</h2>
	<p class="text-sm text-text-muted text-center">{t('setup.audio_desc')}</p>

	{#if outputs.length === 0}
		<p class="text-sm text-text-muted py-4 text-center">{t('setup.audio_no_outputs')}</p>
	{:else}
		<div class="space-y-2">
			{#each outputs as output}
				{@const isSelected = selectedDevice === output.device}
				<button onclick={() => selectAudio(output)}
					class="w-full bg-surface-light rounded-xl p-4 flex items-center gap-3 text-left transition-colors {isSelected ? 'ring-2 ring-primary' : 'hover:bg-surface-lighter'}">
					<div class="w-5 h-5 rounded-full border-2 flex items-center justify-center {isSelected ? 'border-primary' : 'border-surface-lighter'}">
						{#if isSelected}<div class="w-2.5 h-2.5 rounded-full bg-primary"></div>{/if}
					</div>
					<div class="flex-1">
						<span class="text-sm text-text">{output.name}</span>
						<div class="flex gap-1.5 mt-1">
							<span class="text-xs bg-primary/20 text-primary px-2 py-0.5 rounded-full">{TYPE_LABELS[output.type] ?? output.type}</span>
							{#if output.recommended}
								<span class="text-xs bg-green-500/20 text-green-400 px-2 py-0.5 rounded-full">{t('setup.audio_recommended')}</span>
							{/if}
						</div>
					</div>
				</button>
			{/each}
		</div>
	{/if}

	{#if selectedDevice}
		<div class="flex flex-col items-center gap-2">
			<button
				onclick={testAudio}
				disabled={testing}
				aria-label={t('setup.audio_test')}
				class="flex items-center gap-2 px-4 py-2 rounded-lg text-sm font-medium transition-colors bg-surface-light text-text hover:bg-surface-lighter disabled:opacity-50"
			>
				{#if testing}
					<svg class="animate-spin h-4 w-4" viewBox="0 0 24 24" fill="none">
						<circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"></circle>
						<path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z"></path>
					</svg>
				{:else}
					<svg class="h-4 w-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
						<polygon points="11 5 6 9 2 9 2 15 6 15 11 19 11 5"></polygon>
						<path d="M19.07 4.93a10 10 0 0 1 0 14.14M15.54 8.46a5 5 0 0 1 0 7.07"></path>
					</svg>
				{/if}
				{t('setup.audio_test')}
			</button>
			{#if testResult === 'success'}
				<span class="text-sm text-green-400">{t('setup.audio_test_ok')}</span>
			{:else if testResult === 'error'}
				<span class="text-sm text-red-400">{testError || t('setup.audio_test_fail')}</span>
			{/if}

			<!-- Warm "no sound yet" reassurance — a first-time DAC overlay or a
			     hardware swap only produces sound after the final reboot. -->
			<div class="w-full max-w-sm bg-surface-light rounded-xl p-3 flex items-start gap-2">
				<Icon name="help-circle" size={16} class="text-primary mt-0.5 shrink-0" strokeWidth={2} />
				<p class="text-xs text-text-muted text-left">
					{t('setup.audio_reboot_hint')}
				</p>
			</div>

			{#if requiresReboot}
				<p class="text-xs text-amber-400 max-w-sm text-center">{t('setup.audio_reboot_pending')}</p>
			{/if}
		</div>
	{/if}

	{#if error}<InlineError message={error} />{/if}
</div>
