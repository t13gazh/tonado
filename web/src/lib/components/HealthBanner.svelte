<!--
  Inline warning banner for degraded hardware states.
  Shows an amber/red banner with icon and message.

  Usage: <HealthBanner type="warning" message="..." />
-->
<script lang="ts">
	type BannerType = 'warning' | 'error' | 'info';

	let {
		type = 'warning',
		message,
		actionLabel,
		onAction,
	}: {
		type?: BannerType;
		message: string;
		/** Optional way out of the problem. A banner that only states it leaves
		 * the parent with nothing to do (UI_DESIGN_RULE_11: retry in place). */
		actionLabel?: string;
		onAction?: () => void;
	} = $props();

	const colors: Record<BannerType, string> = {
		warning: 'bg-amber-500/10 border-amber-500/30 text-amber-400',
		error: 'bg-red-500/10 border-red-500/30 text-red-400',
		info: 'bg-blue-500/10 border-blue-500/30 text-blue-400',
	};

	const icons: Record<BannerType, string> = {
		warning: 'M12 9v3.75m-9.303 3.376c-.866 1.5.217 3.374 1.948 3.374h14.71c1.73 0 2.813-1.874 1.948-3.374L13.949 3.378c-.866-1.5-3.032-1.5-3.898 0L2.697 16.126ZM12 15.75h.007v.008H12v-.008Z',
		error: 'M12 9v3.75m9-.75a9 9 0 1 1-18 0 9 9 0 0 1 18 0Zm-9 3.75h.008v.008H12v-.008Z',
		info: 'M11.25 11.25l.041-.02a.75.75 0 0 1 1.063.852l-.708 2.836a.75.75 0 0 0 1.063.853l.041-.021M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0Zm-9-3.75h.008v.008H12V8.25Z',
	};
</script>

<!--
  No role here on purpose. The banner strip in the root layout is already a
  live region, and a role on every banner inside it nests one live region in
  another, which can read the same sentence twice -- the same mistake the
  toasts documented and removed (ToastContainer.svelte). Whoever shows a
  banner outside that strip wraps it in their own region, and that region
  stays in the DOM so a banner appearing inside it is actually announced
  (a region inserted together with its text often is not).
-->
<div class="health-banner flex items-start gap-2.5 px-3 py-2.5 rounded-xl border text-sm {colors[type]}">
	<svg class="w-5 h-5 shrink-0 mt-0.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5">
		<path stroke-linecap="round" stroke-linejoin="round" d={icons[type]} />
	</svg>
	<span class="flex-1">{message}</span>
	{#if actionLabel && onAction}
		<!-- Not <Button>: this one inherits the banner's own colour (amber, red,
		     blue) so it reads inside the tinted box. No variant does that, and a
		     variant per banner tone would be three variants with one user each.
		     The 44 px minimum and the focus ring are kept by hand. -->
		<button
			type="button"
			onclick={onAction}
			class="shrink-0 -my-1.5 min-h-11 px-2 inline-flex items-center rounded-lg font-medium underline underline-offset-2 hover:no-underline focus-visible:outline-2 focus-visible:outline-current focus-visible:outline-offset-2"
		>
			{actionLabel}
		</button>
	{/if}
</div>

<style>
	.health-banner {
		opacity: 1;
		transform: translateY(0);
		transition: opacity 200ms ease-out, transform 200ms ease-out;
	}
	@starting-style {
		.health-banner {
			opacity: 0;
			transform: translateY(-4px);
		}
	}
	@media (prefers-reduced-motion: reduce) {
		.health-banner {
			transition: opacity 150ms ease-out;
			transform: none;
		}
		@starting-style {
			.health-banner {
				transform: none;
			}
		}
	}
</style>
