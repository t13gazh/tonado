<script lang="ts">
	import { onMount } from 'svelte';
	import { t } from '$lib/i18n';
	import { authApi, setupApi, ApiError } from '$lib/api';
	import InlineError from '$lib/components/InlineError.svelte';
	import PinInput from '$lib/components/ui/PinInput.svelte';

	interface Props {
		saved: boolean;
		error: string;
		onError: (msg: string) => void;
		onSaved: () => void;
	}

	let { saved = $bindable(), error, onError, onSaved }: Props = $props();

	// Four rows of four digit boxes. The boxes themselves, with their
	// digit-only input, auto-advance, Backspace-back and paste, live in
	// ui/PinInput.svelte -- the settings use the same control since
	// 2026-12-19, and the same markup stood here four times before that.
	const PIN_LENGTH = 4;

	let parentPin = $state('');
	let parentPinRepeat = $state('');
	let expertPin = $state('');
	let expertPinRepeat = $state('');

	let parentRow = $state<PinInput | null>(null);
	let parentRepeatRow = $state<PinInput | null>(null);
	let expertRow = $state<PinInput | null>(null);
	let expertRepeatRow = $state<PinInput | null>(null);

	let saving = $state(false);
	let localError = $state<string | null>(null);

	const expertPairComplete = $derived(expertPin.length > 0 || expertPinRepeat.length > 0);

	// Rows that already handed the cursor on once, so editing a digit inside a
	// full row does not pull the cursor away again.
	type RowId = 'parentRepeat' | 'expert' | 'expertRepeat';
	const advancedRows = new Set<RowId>();

	/** Hand the cursor to the next row, once, and only while it is untouched. */
	function advanceTo(id: RowId, row: PinInput | null): void {
		if (!row || advancedRows.has(id) || !row.isEmpty()) return;
		advancedRows.add(id);
		row.focusFirst(true);
	}

	function validate(): string | null {
		if (parentPin.length < PIN_LENGTH) return t('setup.pin_too_short');
		if (parentPin !== parentPinRepeat) return t('setup.pin_mismatch');
		if (expertPairComplete) {
			if (expertPin.length < PIN_LENGTH) return t('setup.pin_too_short');
			if (expertPin !== expertPinRepeat) return t('setup.pin_mismatch');
		}
		return null;
	}

	async function save() {
		localError = null;
		const err = validate();
		if (err) {
			localError = err;
			onError(err);
			return;
		}
		saving = true;
		try {
			await authApi.setPin('parent', parentPin);
			if (expertPairComplete) {
				await authApi.setPin('expert', expertPin);
			}
			await setupApi.pinDone();
			saved = true;
			onSaved();
		} catch (e) {
			// Translate status-based errors — never leak raw backend strings.
			let msg: string;
			if (e instanceof ApiError) {
				if (e.status === 403) msg = t('setup.pin_access_denied');
				else if (e.status === 401) msg = t('setup.pin_unauthorized');
				else msg = t('setup.pin_save_failed');
			} else {
				msg = t('setup.pin_save_failed');
			}
			localError = msg;
			onError(msg);
		} finally {
			saving = false;
		}
	}

	export function isValid(): boolean {
		return validate() === null;
	}

	export async function submit() {
		await save();
	}

	// Prefer the local (structured) error over the page-level fallback.
	const visibleError = $derived(localError ?? (error ? error : null));

	onMount(() => {
		if (!saved) parentRow?.focusFirst();
	});
</script>

<div class="flex flex-col gap-4">
	<h2 class="text-lg font-semibold text-text text-center">{t('setup.pin_title')}</h2>
	<p class="text-sm text-text-muted text-center">{t('setup.pin_desc')}</p>

	<!-- Parent PIN (required, fixed 4 digits) -->
	<fieldset class="flex flex-col border-0 p-0 m-0" disabled={saving || saved}>
		<legend class="text-sm text-text text-center w-full mb-3">{t('setup.pin_parent_label')}</legend>
		<PinInput
			bind:this={parentRow}
			id="setup-pin-parent"
			label={t('setup.pin_parent_label')}
			bind:value={parentPin}
			disabled={saving || saved}
			invalid={!!visibleError}
			describedBy={visibleError ? 'pin-error' : undefined}
			autocomplete="new-password"
			onComplete={() => advanceTo('parentRepeat', parentRepeatRow)}
		/>
	</fieldset>

	<!-- Parent PIN repeat -->
	<fieldset class="flex flex-col border-0 p-0 m-0" disabled={saving || saved}>
		<legend class="text-sm text-text text-center w-full mb-3">{t('setup.pin_confirm_label')}</legend>
		<PinInput
			bind:this={parentRepeatRow}
			id="setup-pin-parent-repeat"
			label={t('setup.pin_parent_repeat_label')}
			bind:value={parentPinRepeat}
			disabled={saving || saved}
			invalid={!!visibleError}
			describedBy={visibleError ? 'pin-error' : undefined}
			autocomplete="new-password"
			onComplete={() => advanceTo('expert', expertRow)}
		/>
	</fieldset>

	<!-- Expert PIN (optional, also 4 digits) -->
	<fieldset class="flex flex-col border-0 p-0 m-0" disabled={saving || saved}>
		<legend class="text-sm text-text text-center w-full">{t('setup.pin_expert_label')}</legend>
		<p class="text-xs text-text-muted text-center mb-3">{t('setup.pin_expert_hint')}</p>
		<PinInput
			bind:this={expertRow}
			id="setup-pin-expert"
			label={t('setup.pin_expert_label')}
			bind:value={expertPin}
			disabled={saving || saved}
			invalid={!!visibleError}
			describedBy={visibleError ? 'pin-error' : undefined}
			autocomplete="new-password"
			onComplete={() => advanceTo('expertRepeat', expertRepeatRow)}
		/>
	</fieldset>

	<!-- Expert PIN repeat -->
	<fieldset class="flex flex-col border-0 p-0 m-0" disabled={saving || saved}>
		<legend class="text-sm text-text text-center w-full mb-3">{t('setup.pin_confirm_label')}</legend>
		<PinInput
			bind:this={expertRepeatRow}
			id="setup-pin-expert-repeat"
			label={t('setup.pin_expert_repeat_label')}
			bind:value={expertPinRepeat}
			disabled={saving || saved}
			invalid={!!visibleError}
			describedBy={visibleError ? 'pin-error' : undefined}
			autocomplete="new-password"
		/>
	</fieldset>

	{#if saved}
		<p class="text-sm text-green-400 text-center">{t('setup.pin_saved')}</p>
	{/if}

	<InlineError message={visibleError} id="pin-error" />
</div>
