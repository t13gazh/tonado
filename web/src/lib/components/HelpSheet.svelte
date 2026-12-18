<script lang="ts">
	import { t } from '$lib/i18n';
	import Sheet from '$lib/components/ui/Sheet.svelte';
	import Icon from '$lib/components/Icon.svelte';
	import type { HelpEntry } from '$lib/help/entries';

	interface Props {
		open: boolean;
		entry: HelpEntry | null;
		onClose: () => void;
	}

	let { open = $bindable(false), entry, onClose }: Props = $props();

	function close() {
		open = false;
		onClose?.();
	}

	/**
	 * Minimal markdown renderer — supports only what the help content needs:
	 *   - `**bold**`     — wraps in <strong>
	 *   - `[text](url)`  — single inline link with safe attributes
	 * All other input is escaped. Returns a string of sanitised HTML.
	 */
	function escapeHtml(text: string): string {
		return text
			.replace(/&/g, '&amp;')
			.replace(/</g, '&lt;')
			.replace(/>/g, '&gt;')
			.replace(/"/g, '&quot;')
			.replace(/'/g, '&#39;');
	}

	function renderInline(raw: string): string {
		let html = escapeHtml(raw);
		// Bold: **text** — applied before link detection is fine because the
		// escaped text does not contain raw asterisks in URLs.
		html = html.replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>');
		// Link: [text](https://...) — accept http/https only to avoid javascript:
		html = html.replace(
			/\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)/g,
			(_m, label, url) =>
				`<a href="${url}" target="_blank" rel="noopener noreferrer" class="text-primary hover:underline">${label}</a>`
		);
		return html;
	}

	const paragraphs = $derived.by(() => {
		if (!entry) return [] as string[];
		// Each body key resolves to one paragraph. We additionally allow "\n\n"
		// inside a single key to generate multiple paragraphs.
		const out: string[] = [];
		for (const key of entry.bodyKeys) {
			const text = t(key);
			if (!text || text === key) continue;
			for (const chunk of text.split(/\n\n+/)) {
				const trimmed = chunk.trim();
				if (trimmed) out.push(trimmed);
			}
		}
		return out;
	});
</script>

<!-- Escape, the tap beside the card, the focus trap and giving focus back all
     live in Sheet; the browser does them for a modal <dialog>. -->
<Sheet open={open && !!entry} onClose={close} labelledby="help-sheet-title">
	{#if entry}
		<div
			class="help-sheet bg-surface-light w-full sm:w-[28rem] max-h-[85vh] rounded-t-2xl sm:rounded-2xl flex flex-col overflow-hidden"
		>
			<!-- Header: visual drag handle (non-interactive) + close button top-right -->
			<div class="shrink-0 relative flex items-center justify-center px-5 pt-4 pb-2">
				<div class="w-10 h-1 rounded-full bg-surface-lighter sm:hidden" aria-hidden="true"></div>
				<button
					type="button"
					onclick={close}
					aria-label={t('help.close_aria')}
					class="absolute top-3 right-3 p-2 min-h-11 min-w-11 inline-flex items-center justify-center rounded-full text-text-muted hover:text-text hover:bg-surface-lighter transition-colors focus-visible:outline-2 focus-visible:outline-primary focus-visible:outline-offset-2"
				>
					<Icon name="x" size={20} />
				</button>
			</div>

			<!-- Title + scrollable body -->
			<div class="flex-1 overflow-y-auto px-5 pb-5">
				<h2 id="help-sheet-title" class="text-lg font-bold text-text mb-3">
					{t(entry.titleKey)}
				</h2>
				<div class="flex flex-col gap-3 text-sm text-text-muted leading-relaxed">
					{#each paragraphs as paragraph}
						<!-- eslint-disable-next-line svelte/no-at-html-tags -->
						<p>{@html renderInline(paragraph)}</p>
					{/each}
				</div>
			</div>
		</div>
	{/if}
</Sheet>

<style>
	/* Smooth entry: slide up on mobile, fade/scale on desktop.
	   Respects prefers-reduced-motion. The dim itself fades in Sheet. */
	.help-sheet {
		animation: help-slide-up 250ms ease-out;
	}

	@keyframes help-slide-up {
		from {
			transform: translateY(100%);
			opacity: 0;
		}
		to {
			transform: translateY(0);
			opacity: 1;
		}
	}

	@media (min-width: 640px) {
		.help-sheet {
			animation: help-scale-in 200ms ease-out;
		}
		@keyframes help-scale-in {
			from {
				transform: scale(0.96);
				opacity: 0;
			}
			to {
				transform: scale(1);
				opacity: 1;
			}
		}
	}

	@media (prefers-reduced-motion: reduce) {
		.help-sheet {
			animation: none;
		}
	}
</style>
