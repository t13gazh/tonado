<script lang="ts">
	import { onDestroy } from 'svelte';
	import { t } from '$lib/i18n';
	import { ApiError, setupApi, player, type HardwareAudioOutput } from '$lib/api';
	import Button from '$lib/components/ui/Button.svelte';
	import Icon from '$lib/components/Icon.svelte';
	import Spinner from '$lib/components/Spinner.svelte';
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
	// The timer that clears a success message. Held, because without the
	// handle the timer of one attempt wipes out the result of the next:
	// success at t=0 (4 s), another press at t=3 s, and at t=4 s the old
	// timer clears the fresh message.
	let clearTimer: ReturnType<typeof setTimeout> | null = null;

	onDestroy(() => { if (clearTimer) clearTimeout(clearTimer); });

	async function testAudio() {
		if (!selectedDevice) return;
		if (clearTimer) { clearTimeout(clearTimer); clearTimer = null; }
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
			// Success fades, a failure does not: it names something to do
			// ("stop the music and test again"), and whoever is looking at the
			// box instead of the phone would never read it. It goes away with
			// the next press, which clears it above.
			if (testResult === 'success') {
				clearTimer = setTimeout(() => { testResult = null; clearTimer = null; }, 4000);
			}
		}
	}

	// Both overlay-controlled outputs can be absent from the live list: an I2S DAC
	// has no sound card until its overlay is live, and the onboard jack has none
	// once that overlay replaced it. Offer the missing one by hand, so a fresh
	// image can switch the amplifier on and a box running on it can get back to
	// the jack (the backend maps "i2s" / "analog" to the overlay).
	const outputs = $derived<HardwareAudioOutput[]>([
		...hardwareAudio,
		...(hardwareAudio.some((o) => o.type === 'i2s')
			? []
			: [{ name: t('setup.audio_i2s_manual'), type: 'i2s', device: 'i2s', recommended: false }]),
		...(hardwareAudio.some((o) => o.type === 'analog')
			? []
			: [{ name: t('setup.audio_analog_manual'), type: 'analog', device: 'analog', recommended: false }]),
	]);

	const TYPE_LABELS: Record<string, string> = {
		i2s: 'I2S DAC',
		hdmi: 'HDMI',
		usb: 'USB',
		analog: 'Analog',
		bluetooth: 'Bluetooth',
	};

	/**
	 * Roving tabindex: exactly one entry is reachable with Tab, the arrow keys
	 * move within the group.
	 *
	 * Here the arrows move the focus only -- they do NOT select, unlike every
	 * other choice in the app. Picking an output is not a harmless value
	 * change: for the plug-on amplifier it rewrites the firmware's config.txt
	 * and flags a pending reboot, and moving on to HDMI does not undo that.
	 * Arrowing past that entry would leave a box that boots with the DAC
	 * overlay while the app says HDMI -- no sound, and no hint either, because
	 * the last answer clears the reboot notice. WAI-ARIA allows exactly this
	 * variant when selecting has side effects: move with the arrows, choose
	 * with Enter, Space or a tap.
	 */
	let refs = $state<Record<string, HTMLButtonElement | null>>({});
	let focusIndex = $state(0);
	const selectedIndex = $derived(outputs.findIndex((o) => o.device === selectedDevice));

	// The focus follows a selection made elsewhere (a tap, the stored value),
	// so Tab always lands on something sensible.
	$effect(() => {
		if (selectedIndex >= 0) focusIndex = selectedIndex;
	});

	function onKeydown(event: KeyboardEvent) {
		const forward = event.key === 'ArrowDown' || event.key === 'ArrowRight';
		const back = event.key === 'ArrowUp' || event.key === 'ArrowLeft';
		if (!forward && !back) return;
		event.preventDefault();
		const n = outputs.length;
		if (n === 0) return;
		focusIndex = (focusIndex + (forward ? 1 : -1) + n) % n;
		const target = outputs[focusIndex];
		refs[target.device]?.focus();
	}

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
		<!--
		  A radiogroup, not a stack of buttons. It draws radio dots and behaves
		  like a choice, so it has to answer like one: the group has a name, each
		  entry says whether it is the chosen one, and the arrow keys walk the
		  list. Unlike the other choices in the app, selection does NOT follow
		  focus here -- the note at onKeydown says why.
		-->
		<div class="space-y-2" role="radiogroup" aria-label={t('setup.audio_select')}>
			{#each outputs as output, index}
				{@const isSelected = selectedDevice === output.device}
				{@const reachable = index === focusIndex}
				<button
					bind:this={refs[output.device]}
					type="button"
					role="radio"
					aria-checked={isSelected}
					tabindex={reachable ? 0 : -1}
					onkeydown={onKeydown}
					onclick={() => selectAudio(output)}
					class="w-full bg-surface-light rounded-xl p-4 flex items-center gap-3 text-left transition-colors focus-visible:outline-2 focus-visible:outline-primary focus-visible:outline-offset-2 {isSelected ? 'ring-2 ring-primary' : 'hover:bg-surface-lighter'}">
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
			<!-- The shared button: 44 px, one hover state, one spinner. The
			     aria-label it used to carry only repeated the text beside it. -->
			<Button variant="secondary" onclick={testAudio} disabled={testing}>
				{#if testing}
					<Spinner size="sm" />
				{:else}
					<svg class="h-4 w-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
						<polygon points="11 5 6 9 2 9 2 15 6 15 11 19 11 5"></polygon>
						<path d="M19.07 4.93a10 10 0 0 1 0 14.14M15.54 8.46a5 5 0 0 1 0 7.07"></path>
					</svg>
				{/if}
				{t('setup.audio_test')}
			</Button>
			<!-- Always in the tree, so a screen reader announces the result when
			     it appears; min-h keeps the layout from jumping. -->
			<p role="status" aria-live="polite" aria-atomic="true" class="min-h-5 text-sm text-center">
				{#if testResult === 'success'}
					<span class="text-green-400">{t('setup.audio_test_ok')}</span>
				{:else if testResult === 'error'}
					<span class="text-red-400">{testError || t('setup.audio_test_fail')}</span>
				{/if}
			</p>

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
