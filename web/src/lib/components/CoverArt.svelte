<script lang="ts">
	/**
	 * CoverArt — displays an album/track cover with a deterministic gradient + initial fallback.
	 *
	 * Props:
	 *   src   — URL to the cover endpoint. If the request fails or `src` is empty,
	 *           the fallback (gradient + initial from `title`) is rendered.
	 *   title — used for the fallback initial and the img aria-label.
	 *   size  — 'sm' | 'md' | 'lg' (default 'md'). Only affects the letter size in the fallback.
	 *   eager — when true, disables `loading="lazy"` on the `<img>` element. Use for
	 *           above-the-fold covers (player hero) to avoid a first-paint gap.
	 */

	type Size = 'sm' | 'md' | 'lg';

	interface Props {
		src?: string;
		title: string;
		size?: Size;
		eager?: boolean;
	}

	const { src, title, size = 'md', eager = false }: Props = $props();

	let failed = $state(false);
	// `loaded` gates the fade-in. The fallback gradient stays painted until the
	// image actually arrives, so users never see a transparent container.
	let loaded = $state(false);

	// Reset `failed`/`loaded` when the src changes so a new cover gets a fresh attempt.
	let currentSrc = $state('');
	$effect(() => {
		if (src !== currentSrc) {
			currentSrc = src ?? '';
			failed = false;
			loaded = false;
		}
	});

	// Initial: first printable char of `title`, uppercased. UTF-8 safe for ä/ö/ü.
	const initial = $derived.by(() => {
		const trimmed = (title ?? '').trim();
		if (!trimmed) return '?';
		// Iterator handles surrogate pairs and combining marks safely.
		const first = [...trimmed][0];
		return (first ?? '?').toLocaleUpperCase('de-DE');
	});

	// Deterministic hash → HSL gradient.
	// Simple FNV-1a variant so the same title always yields the same colours.
	function hash(s: string): number {
		let h = 0x811c9dc5;
		for (let i = 0; i < s.length; i++) {
			h ^= s.charCodeAt(i);
			h = (h * 0x01000193) >>> 0;
		}
		return h;
	}

	const gradient = $derived.by(() => {
		const h = hash(title || 'tonado');
		const hue1 = h % 360;
		const hue2 = (hue1 + 40) % 360;
		// Warm, saturated-but-soft palette — readable in both dark and light contexts.
		return `linear-gradient(135deg, hsl(${hue1} 62% 55%), hsl(${hue2} 58% 42%))`;
	});

	// A 16 px radius on a 32 px thumbnail turns it into a circle, and inside a
	// 12 px card it is rounder than its own container (inner radius should be
	// outer minus padding). The radius follows the size instead of being fixed.
	const radius = $derived(size === 'sm' ? 'rounded-lg' : size === 'lg' ? 'rounded-2xl' : 'rounded-xl');

	const letterClass = $derived(
		size === 'sm' ? 'text-xl' : size === 'lg' ? 'text-7xl' : 'text-4xl'
	);

	function handleError(e: Event) {
		// Race-safety: a stale response from the previous `src` must not clobber
		// the current load state. If the image that errored is no longer the one
		// bound to the element, ignore the event. We compare via getAttribute
		// because `el.src` is a fully-resolved URL while `src` is the raw prop —
		// endsWith() would be fragile for URLs that share a suffix.
		const el = e.currentTarget as HTMLImageElement | null;
		if (el && src && el.getAttribute('src') !== src) return;
		failed = true;
		loaded = false;
	}

	function handleLoad(e: Event) {
		// Race-safety: when the user skips tracks faster than the network can
		// deliver, a prior response may arrive after `src` already points at the
		// next cover. Only flip `loaded` on if the loaded image matches the
		// current `src` prop — otherwise we would flash the previous track's art.
		// getAttribute('src') returns the raw value as set in the template, which
		// matches the `src` prop exactly (no resolution / no query-suffix overlap).
		const el = e.currentTarget as HTMLImageElement | null;
		if (el && src && el.getAttribute('src') !== src) return;
		loaded = true;
	}

	const showImage = $derived(!failed && !!src);
</script>

<div
	class="relative w-full h-full {radius} overflow-hidden flex items-center justify-center shadow-xl"
	style={`background: ${gradient}`}
	aria-label={title}
	role="img"
>
	<!-- Fallback initial is always painted; image fades in on top once it loads.
	     This prevents a transparent-container flash above the surface colour while
	     the network request is in flight. -->
	<span
		class="absolute inset-0 flex items-center justify-center font-bold text-white drop-shadow-sm select-none {letterClass}"
		aria-hidden="true"
	>
		{initial}
	</span>
	{#if showImage}
		<img
			src={src}
			alt={title}
			loading={eager ? 'eager' : 'lazy'}
			decoding="async"
			onerror={handleError}
			onload={handleLoad}
			class="absolute inset-0 w-full h-full object-cover transition-opacity duration-200 {loaded ? 'opacity-100' : 'opacity-0'}"
		/>
	{/if}
</div>
