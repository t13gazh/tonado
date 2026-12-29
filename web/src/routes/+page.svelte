<script lang="ts">
	import Slider from '$lib/components/ui/Slider.svelte';
	import { t } from '$lib/i18n';
	import { player, authApi, library } from '$lib/api';
	import { getPlayerState, getSleepTimer, setSleepTimer } from '$lib/stores/player.svelte';
	import HealthBanner from '$lib/components/HealthBanner.svelte';
	import CoverArt from '$lib/components/CoverArt.svelte';
	import { formatTime, parseTrackName } from '$lib/utils';
	import { getBrowserAudioActive, getBrowserAudioLoading, startBrowserAudio, stopBrowserAudio } from '$lib/stores/browser-audio.svelte';
	import { isMpdConnected } from '$lib/stores/health.svelte';
	import { addToast } from '$lib/stores/toast.svelte';
	import { tick, onMount } from 'svelte';

	const mpdOk = $derived(isMpdConnected());
	const playerState = $derived(getPlayerState());
	const isPlaying = $derived(playerState.state === 'playing');
	const isStopped = $derived(playerState.state === 'stopped');
	const hasTrack = $derived(playerState.current_track !== '');
	const isLastTrack = $derived(playerState.playlist_position >= playerState.playlist_length - 1);
	const canPlay = $derived(hasTrack || playerState.playlist_length > 0);
	const canSeek = $derived(!playerState.is_stream && playerState.duration > 0);
	const hasQueue = $derived(playerState.playlist_length > 1);
	const isLiveStream = $derived(playerState.is_stream && playerState.playlist_length <= 1);
	const trackInfo = $derived(parseTrackName(playerState.current_track));

	// Cover source: only for local tracks (not streams/podcasts with absolute URLs).
	// current_uri is the MPD URI — a relative path for local files, an http(s) URL otherwise.
	const coverSrc = $derived.by(() => {
		if (!hasTrack) return undefined;
		const uri = playerState.current_uri;
		if (!uri) return undefined;
		if (uri.startsWith('http://') || uri.startsWith('https://')) {
			return `/api/streams/cover?uri=${encodeURIComponent(uri)}`;
		}
		return library.coverUrl(uri, 'track');
	});
	const coverTitle = $derived(trackInfo.title || playerState.current_album || 'Tonado');

	let volumeChanging = $state(false);
	let localVolume = $state(50);
	let muted = $state(false);
	let outputs = $state<{ id: number; name: string; enabled: boolean }[]>([]);
	const browserPlaying = $derived(getBrowserAudioActive());
	const browserLoading = $derived(getBrowserAudioLoading());
	let premuteVolume = $state(50);
	const shuffleOn = $derived(playerState.shuffle);
	let seekDragging = $state(false);
	let seekOverride = $state(false);
	let seekThumbVisible = $state(false);
	let seekLocalProgress = $state(0);
	let seekHideTimer: ReturnType<typeof setTimeout> | null = null;

	const progress = $derived((seekDragging || seekOverride) ? seekLocalProgress : (playerState.duration > 0 ? (playerState.elapsed / playerState.duration) * 100 : 0));

	$effect(() => {
		if (!volumeChanging) {
			// Never shown above the maximum, whatever the box last reported (a limit lowered a
			// moment ago, a value from before it was set).
			localVolume = Math.min(playerState.volume, playerState.volume_limit);
		}
	});

	function handleVolumeStart() {
		volumeChanging = true;
	}

	function handleVolumeEnd() {
		const v = localVolume;
		player.volume(v).then(() => {
			localVolume = v;
			volumeChanging = false;
		}).catch(() => {
			volumeChanging = false;
		});
	}


	function toggleMute() {
		if (muted) {
			muted = false;
			// The maximum may have been lowered while muted.
			localVolume = Math.min(premuteVolume, playerState.volume_limit);
			player.volume(localVolume);
		} else {
			premuteVolume = localVolume;
			muted = true;
			localVolume = 0;
			player.volume(0);
		}
	}

	function toggleShuffle() {
		player.toggleRandom();
	}

	function getSeekRatio(e: PointerEvent | MouseEvent): number {
		const bar = e.currentTarget as HTMLElement;
		const rect = bar.getBoundingClientRect();
		return Math.max(0, Math.min(1, (e.clientX - rect.left) / rect.width));
	}

	function handleSeekDragStart(e: PointerEvent) {
		seekDragging = true;
		seekThumbVisible = true;
		seekLocalProgress = getSeekRatio(e) * 100;
		(e.currentTarget as HTMLElement).setPointerCapture(e.pointerId);
	}

	function handleSeekDragMove(e: PointerEvent) {
		if (!seekDragging) return;
		seekLocalProgress = getSeekRatio(e) * 100;
	}

	function handleSeekDragEnd(e: PointerEvent) {
		if (seekDragging) {
			const ratio = seekLocalProgress / 100;
			seekDragging = false;
			seekOverride = true;
			player.seek(ratio * playerState.duration).then(() => { seekOverride = false; }).catch(() => { seekOverride = false; });
		}
		showSeekThumb();
	}

	function handleSeekClick(e: MouseEvent) {
		if (seekDragging) return;
		const bar = e.currentTarget as HTMLElement;
		const rect = bar.getBoundingClientRect();
		const ratio = Math.max(0, Math.min(1, (e.clientX - rect.left) / rect.width));
		seekLocalProgress = ratio * 100;
		seekOverride = true;
		player.seek(ratio * playerState.duration).then(() => { seekOverride = false; }).catch(() => { seekOverride = false; });
		showSeekThumb();
	}

	function showSeekThumb() {
		seekThumbVisible = true;
		if (seekHideTimer) clearTimeout(seekHideTimer);
		seekHideTimer = setTimeout(() => { seekThumbVisible = false; }, 2000);
	}

	// `_title` is only passed so the action's update() re-runs when the title changes.
	function marquee(node: HTMLElement, _title?: string) {
		function setup() {
			const span = node.querySelector('.marquee-text') as HTMLElement;
			if (!span) return;
			span.style.animation = 'none';
			span.style.transform = '';
			node.classList.remove('marquee-active');
			// The scrolling title is driven by an inline style, which beats any
			// CSS @media rule — so reduced motion has to be asked here. Without
			// the scroll the title is simply cut off, which is the calm option.
			if (window.matchMedia?.('(prefers-reduced-motion: reduce)').matches) return;
			requestAnimationFrame(() => {
				const overflow = span.scrollWidth - node.clientWidth;
				if (overflow > 5) {
					node.classList.add('marquee-active');
					// Recalculate with padding applied
					requestAnimationFrame(() => {
						const newOverflow = span.scrollWidth - node.clientWidth;
						const scrollDuration = Math.max(4, newOverflow / 25);
						const totalDuration = scrollDuration + 3;
						span.style.setProperty('--marquee-distance', `-${newOverflow + 16}px`);
						span.style.animation = `marquee-scroll ${totalDuration}s ease-in-out infinite`;
					});
				}
			});
		}
		setup();
		return { update: () => { tick().then(setup); } };
	}

	// Sleep timer state — authoritative snapshot lives in the player store
	// (fed by WebSocket `sleep_timer` events + REST poll fallback); the
	// local `sleepTick` drives the countdown display between updates.
	const sleepSnapshot = $derived(getSleepTimer());
	let sleepTick = $state(0); // monotonic ms, bumped once per second while active
	let sleepCancelling = $state(false);
	let sleepMenuOpen = $state(false);
	let sleepExtending = $state(false);
	let sleepPillRef: HTMLDivElement | null = $state(null);
	let sleepMenuRef: HTMLDivElement | null = $state(null);
	let sleepTriggerRef: HTMLButtonElement | null = $state(null);
	let sleepExtend5Ref: HTMLButtonElement | null = $state(null);
	let sleepExtend10Ref: HTMLButtonElement | null = $state(null);
	let sleepCancelRef: HTMLButtonElement | null = $state(null);
	// Inline bump feedback — replaces the overlapping toast. `sleepBumpAmount`
	// drives the flying "+N" bubble over the pill; `sleepBumping` briefly
	// scales the remaining-time text to signal the moment of impact.
	let sleepBumpAmount = $state(0);
	let sleepBumping = $state(false);
	// Not reactive — just a handle list for cleanup. Marked `$state` to silence
	// the non_reactive_update lint; Svelte will still let us reassign freely.
	let sleepBumpTimers = $state<ReturnType<typeof setTimeout>[]>([]);

	// Compute remaining seconds from the last authoritative snapshot plus
	// wall-clock drift since it arrived. `sleepTick` forces a recompute.
	const sleepRemaining = $derived.by(() => {
		sleepTick; // subscribe to tick
		if (!sleepSnapshot.active) return sleepSnapshot.remaining_seconds;
		// Fade runs INSIDE the countdown now: remaining keeps counting down
		// during fade, too, so the wall-clock drift still applies.
		const driftSec = sleepSnapshot.received_at
			? Math.max(0, (performance.now() - sleepSnapshot.received_at) / 1000)
			: 0;
		return Math.max(0, Math.floor(sleepSnapshot.remaining_seconds - driftSec));
	});
	const sleepFading = $derived(sleepSnapshot.active && sleepSnapshot.fading);
	// Keep the pill visible while the fade is still in progress, even when
	// the per-second remaining display has ticked to 0 on the client.
	const sleepVisible = $derived(sleepSnapshot.active && (sleepFading || sleepRemaining > 0));
	// Warn-styling (final minute) is suppressed during fade — fade owns its own style.
	const sleepFinalMinute = $derived(sleepVisible && !sleepFading && sleepRemaining < 60);
	// Display label:
	// - fading → dedicated text, no countdown
	// - < 60s → per-second "Noch X Sek."
	// - >= 60s → per-minute "X Min." (quantized so the label only flips on minute boundaries)
	const sleepLabel = $derived.by(() => {
		if (sleepFading) {
			return t('player.sleep_fading_seconds', { seconds: Math.max(0, sleepRemaining) });
		}
		if (sleepRemaining < 60) {
			return t('player.sleep_seconds', { seconds: Math.max(0, sleepRemaining) });
		}
		return t('player.sleep_minutes', { minutes: Math.floor(sleepRemaining / 60) });
	});
	// Stable text for screen readers: only changes on minute boundaries, fade entry, or final-minute entry
	const sleepAnnounce = $derived.by(() => {
		if (!sleepVisible) return '';
		if (sleepFading) return t('player.sleep_announce_fading');
		if (sleepRemaining < 60) return t('player.sleep_announce_final');
		return t('player.sleep_announce_minutes', { minutes: Math.floor(sleepRemaining / 60) });
	});

	async function pollSleepTimer() {
		if (sleepCancelling) return; // avoid overwriting optimistic cancel state
		try {
			const res = await authApi.sleepTimer();
			setSleepTimer({
				active: res.active,
				remaining_seconds: Math.max(0, Math.floor(res.remaining_seconds)),
				fading: !!res.fading,
			});
		} catch {
			// On failure: keep last known state to avoid flicker
		}
	}

	async function cancelSleepTimer() {
		if (sleepCancelling) return;
		sleepCancelling = true;
		try {
			await authApi.cancelSleepTimer();
			setSleepTimer({ active: false, remaining_seconds: 0, fading: false });
			sleepMenuOpen = false;
		} catch {
			addToast(t('player.sleep_cancel_failed'), 'error');
		} finally {
			sleepCancelling = false;
		}
	}

	function toggleSleepMenu() {
		if (!sleepVisible) return;
		// During fade-out extend/cancel buttons make no functional sense:
		// the backend rejects /extend with 409 and cancel cannot un-stop
		// the imminent playback halt cleanly. Keep the menu closed.
		if (sleepFading) return;
		sleepMenuOpen = !sleepMenuOpen;
	}

	function closeSleepMenu(returnFocus: boolean = true) {
		if (!sleepMenuOpen) return;
		sleepMenuOpen = false;
		if (returnFocus) {
			// Return focus to the trigger pill (WAI-ARIA APG menu pattern)
			queueMicrotask(() => sleepTriggerRef?.focus());
		}
	}

	// Auto-focus first menu item when menu opens (WAI-ARIA APG menu pattern)
	$effect(() => {
		if (sleepMenuOpen) {
			queueMicrotask(() => sleepExtend5Ref?.focus());
		}
	});

	function sleepMenuItems(): HTMLButtonElement[] {
		return [sleepExtend5Ref, sleepExtend10Ref, sleepCancelRef].filter(
			(el): el is HTMLButtonElement => el !== null,
		);
	}

	function handleSleepMenuItemKeydown(e: KeyboardEvent) {
		const items = sleepMenuItems();
		if (items.length === 0) return;
		const currentIndex = items.indexOf(document.activeElement as HTMLButtonElement);
		if (e.key === 'ArrowDown' || e.key === 'ArrowRight') {
			e.preventDefault();
			const next = currentIndex < 0 ? 0 : (currentIndex + 1) % items.length;
			items[next]?.focus();
		} else if (e.key === 'ArrowUp' || e.key === 'ArrowLeft') {
			e.preventDefault();
			const prev = currentIndex <= 0 ? items.length - 1 : currentIndex - 1;
			items[prev]?.focus();
		} else if (e.key === 'Home') {
			e.preventDefault();
			items[0]?.focus();
		} else if (e.key === 'End') {
			e.preventDefault();
			items[items.length - 1]?.focus();
		}
		// Tab is NOT intercepted — lets focus leave the menu naturally.
	}

	async function extendSleepTimer(minutes: number) {
		if (sleepExtending) return;
		sleepExtending = true;
		try {
			const res = await authApi.extendSleepTimer(minutes);
			const remaining = Math.max(0, Math.floor(res.remaining_seconds));
			setSleepTimer({
				active: remaining > 0,
				remaining_seconds: remaining,
				fading: false,
			});
			closeSleepMenu(true);
			// Cancel any in-flight bump so consecutive +5 / +10 don't stack.
			for (const id of sleepBumpTimers) clearTimeout(id);
			sleepBumpTimers = [];
			sleepBumpAmount = minutes;
			sleepBumping = false;
			// Two timers: the `+N` bubble travels down over ~420 ms (see CSS
			// keyframes), and right when it reaches the pill we flip
			// `sleepBumping` on so the remaining-time text scales up briefly.
			sleepBumpTimers.push(
				setTimeout(() => { sleepBumping = true; }, 340),
				setTimeout(() => { sleepBumping = false; }, 640),
				setTimeout(() => { sleepBumpAmount = 0; sleepBumpTimers = []; }, 720),
			);
		} catch {
			addToast(t('player.sleep_extend_failed'), 'error');
		} finally {
			sleepExtending = false;
		}
	}

	function handleSleepMenuKeydown(e: KeyboardEvent) {
		if (e.key === 'Escape' && sleepMenuOpen) {
			closeSleepMenu(true);
		}
	}

	function handleSleepDocClick(e: MouseEvent) {
		if (!sleepMenuOpen) return;
		const target = e.target as Node;
		if (sleepMenuRef?.contains(target)) return;
		if (sleepPillRef?.contains(target)) return;
		// Outside click → close without stealing focus from the clicked element
		closeSleepMenu(false);
	}

	// Constant 1s tick — keeps the 60s boundary transition crisp (an adaptive
	// 30s/1s cadence could leave the pill stuck at "1 Min." for up to 29s past
	// the boundary before re-binding at 1s). The re-render cost is negligible:
	// `sleepLabel` only changes on minute boundaries (>60s) or per-second in
	// the final minute, and `sleepAnnounce` stays stable across whole minutes
	// so aria-live screen readers only speak on minute flips / final-minute
	// entry / fade entry. During fade-out no tick is needed.
	$effect(() => {
		if (!sleepSnapshot.active) return;
		// Re-enter on each snapshot change (start/extend/cancel/fade)
		void sleepSnapshot.received_at;
		// Fade now runs inside the countdown — keep ticking so the
		// per-second "Noch {s} Sek. (wird leiser)" label stays live.
		const id = setInterval(() => { sleepTick = performance.now(); }, 1000);
		return () => clearInterval(id);
	});

	onMount(() => {
		player.outputs().then(o => { outputs = o; }).catch(() => {});

		pollSleepTimer();
		// WebSocket pushes authoritative updates; poll only as a fallback
		// in case the socket drops silently. 30s is fine for recovery.
		const pollId = setInterval(pollSleepTimer, 30_000);
		// Resync on tab focus: setInterval throttles to ~1/min in hidden tabs
		const onVisible = () => { if (!document.hidden) pollSleepTimer(); };
		document.addEventListener('visibilitychange', onVisible);

		// Sleep-menu: Escape + outside click
		document.addEventListener('keydown', handleSleepMenuKeydown);
		document.addEventListener('click', handleSleepDocClick);

		return () => {
			clearInterval(pollId);
			document.removeEventListener('visibilitychange', onVisible);
			document.removeEventListener('keydown', handleSleepMenuKeydown);
			document.removeEventListener('click', handleSleepDocClick);
		};
	});

	// Browser-audio reload on track change is driven by the backend
	// WebSocket event ``player_stream_ready`` (handled in the player
	// store).  No local $effect needed — the backend knows when MPD's
	// httpd encoder has bytes for the new track, so we reconnect on a
	// deterministic signal instead of racing a timeout.

	async function toggleBrowserAudio() {
		if (browserPlaying) {
			stopBrowserAudio();
		} else {
			// Ensure MPD httpd output is enabled before starting
			const browserOut = outputs.find(o => o.name === 'Browser');
			if (browserOut && !browserOut.enabled) {
				await player.toggleOutput(browserOut.id, true);
				outputs = await player.outputs();
			}
			startBrowserAudio();
		}
	}

	function handleToggle() {
		if (playerState.state === 'stopped' && playerState.playlist_length > 0) {
			player.play();
		} else {
			player.toggle();
		}
	}


</script>

<div class="relative flex flex-col items-center justify-between min-h-full px-4 py-4 gap-3 sm:px-6 sm:py-6 sm:gap-5 max-[374px]:gap-2 max-[374px]:py-2 landscape:py-2 landscape:gap-2">

	<!-- Sleep timer indicator: absolute so it does not push cover art down.
	     `flex flex-col items-center` keeps the pill visually centered inside
	     the wrapper even when the (wider) menu expands below it — without
	     this, the pill sits flush-left and drifts left as the menu grows. -->
	{#if sleepVisible}
		<div bind:this={sleepPillRef} class="absolute top-4 left-1/2 -translate-x-1/2 z-10 flex flex-col items-center">
			<button
				bind:this={sleepTriggerRef}
				type="button"
				onclick={toggleSleepMenu}
				aria-haspopup={sleepFading ? undefined : 'menu'}
				aria-expanded={sleepFading ? undefined : sleepMenuOpen}
				aria-disabled={sleepFading || undefined}
				aria-label={sleepFading ? t('player.sleep_announce_fading') : t('player.sleep_menu_aria')}
				class="relative flex items-center gap-1.5 pl-3 pr-3 py-1.5 rounded-full text-xs shadow-lg backdrop-blur-sm transition-[transform,background-color,color,opacity] duration-150 ease-out min-h-11 touch-manipulation hover:opacity-90 active:scale-[0.97] {sleepFading ? 'bg-primary text-white ring-1 ring-primary-light/40 animate-pulse cursor-default' : sleepFinalMinute ? 'bg-amber-500 text-neutral-900 ring-1 ring-amber-300/50' : 'bg-surface-light/95 text-text ring-1 ring-white/5'}"
			>
				<svg class="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
					<path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z"/>
				</svg>
				<span class="font-medium inline-block transition-transform duration-200 ease-out {sleepBumping ? 'scale-125' : 'scale-100'}" aria-hidden="true">
					{#if sleepFading}{sleepLabel}{:else}{t('player.sleep_remaining', { time: sleepLabel })}{/if}
				</span>
				{#if sleepBumpAmount > 0 && !sleepFading}
					<!-- Flying "+N" bubble: starts above the pill and drops into it,
					     timed to arrive as the time text scales up. Uses a keyed
					     element so repeated taps restart the animation. -->
					{#key sleepBumpAmount + '-' + sleepBumpTimers.length}
						<span class="sleep-bump pointer-events-none absolute left-1/2 -translate-x-1/2 font-semibold text-primary-light" aria-hidden="true">+{sleepBumpAmount}</span>
					{/key}
				{/if}
				<span class="sr-only" aria-live="polite">{sleepAnnounce}</span>
			</button>

			{#if sleepMenuOpen && !sleepFading}
				<div
					bind:this={sleepMenuRef}
					role="menu"
					onkeydown={handleSleepMenuItemKeydown}
					class="sleep-menu mt-2 flex items-center gap-1 p-1 rounded-full bg-surface-light shadow-lg border border-surface-lighter"
				>
					<button
						bind:this={sleepExtend5Ref}
						type="button"
						role="menuitem"
						onclick={() => extendSleepTimer(5)}
						disabled={sleepExtending}
						class="px-3 py-1.5 min-h-11 rounded-full text-xs font-medium text-text hover:bg-primary hover:text-white transition-[transform,background-color,color,opacity] duration-150 ease-out active:scale-[0.97] disabled:opacity-40 touch-manipulation"
						aria-label={t('player.sleep_extend_5_aria')}
					>
						{t('player.sleep_extend_5')}
					</button>
					<button
						bind:this={sleepExtend10Ref}
						type="button"
						role="menuitem"
						onclick={() => extendSleepTimer(10)}
						disabled={sleepExtending}
						class="px-3 py-1.5 min-h-11 rounded-full text-xs font-medium text-text hover:bg-primary hover:text-white transition-[transform,background-color,color,opacity] duration-150 ease-out active:scale-[0.97] disabled:opacity-40 touch-manipulation"
						aria-label={t('player.sleep_extend_10_aria')}
					>
						{t('player.sleep_extend_10')}
					</button>
					<button
						bind:this={sleepCancelRef}
						type="button"
						role="menuitem"
						onclick={cancelSleepTimer}
						disabled={sleepCancelling}
						class="p-2 min-h-11 min-w-11 flex items-center justify-center rounded-full text-text-muted hover:bg-surface-lighter hover:text-text transition-[transform,background-color,color,opacity] duration-150 ease-out active:scale-[0.97] disabled:opacity-40 touch-manipulation"
						aria-label={t('player.sleep_cancel')}
					>
						<svg class="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
							<line x1="18" y1="6" x2="6" y2="18"/>
							<line x1="6" y1="6" x2="18" y2="18"/>
						</svg>
					</button>
				</div>
			{/if}
		</div>
	{/if}

	<!-- Cover Art -->
	<div class="w-full max-w-[min(70vw,38vh,18rem)] aspect-square shrink-0 landscape:max-w-[min(28vw,55vh)]">
		{#if hasTrack}
			<!-- CoverArt reacts to `src`/`title` changes via $effect internally;
			     a {#key} wrapper would force a full remount and cause a flash. -->
			<CoverArt src={coverSrc} title={coverTitle} size="lg" eager />
		{:else}
			<div class="w-full h-full rounded-2xl bg-surface-light flex items-center justify-center shadow-xl">
				<svg class="w-20 h-20 text-text-muted opacity-30" viewBox="0 0 24 24" fill="currentColor">
					<path d="M12 3v10.55c-.59-.34-1.27-.55-2-.55C7.79 13 6 14.79 6 17s1.79 4 4 4 4-1.79 4-4V7h4V3h-6z"/>
				</svg>
			</div>
		{/if}
	</div>

	<!-- Track info below cover -->
	{#if hasTrack}
		<div class="text-center max-w-sm w-full overflow-hidden mt-2 sm:mt-3 shrink-0">
			{#if trackInfo.folder || playerState.current_album}
				<p class="text-xs text-text-muted truncate">{playerState.current_album || trackInfo.folder}</p>
			{/if}
			{#key trackInfo.title}
				<p class="text-lg font-semibold text-text mt-0.5 marquee-container animate-fade-up" use:marquee={trackInfo.title}>
					<span class="marquee-text">{trackInfo.title}</span>
				</p>
			{/key}
		</div>
	{:else}
		<p class="text-sm text-text-muted">{t('player.no_track')}</p>
	{/if}

	<!-- Progress bar -->
	<div class="w-full max-w-sm shrink-0">
		{#if playerState.loading}
			<div class="w-full h-2 bg-surface-lighter rounded-full overflow-hidden">
				<div class="h-full w-1/3 bg-primary rounded-full animate-indeterminate"></div>
			</div>
			<div class="flex justify-center mt-1">
				<span class="text-xs text-text-muted">{t('player.loading')}</span>
			</div>
		{:else}
			<div
				role="slider"
				tabindex={canSeek ? 0 : -1}
				aria-label={t('player.seek')}
				aria-valuemin={0}
				aria-valuemax={Math.round(playerState.duration)}
				aria-valuenow={Math.round(playerState.elapsed)}
				aria-valuetext={`${formatTime(playerState.elapsed)} / ${formatTime(playerState.duration)}`}
				class="w-full h-2 bg-surface-lighter rounded-full relative {canSeek ? 'cursor-pointer touch-none' : 'cursor-default opacity-50'}"
				onclick={canSeek ? handleSeekClick : undefined}
				onpointerdown={canSeek ? handleSeekDragStart : undefined}
				onpointermove={canSeek ? handleSeekDragMove : undefined}
				onpointerup={canSeek ? handleSeekDragEnd : undefined}
				onkeydown={canSeek ? (e) => {
					const step = e.shiftKey ? 30 : 5;
					if (e.key === 'ArrowRight') { e.preventDefault(); player.seek(Math.min(playerState.duration, playerState.elapsed + step)); }
					else if (e.key === 'ArrowLeft') { e.preventDefault(); player.seek(Math.max(0, playerState.elapsed - step)); }
				} : undefined}
			>
				<div
					class="h-full bg-primary rounded-full pointer-events-none"
					style="width: {progress}%; transition: width {seekDragging ? '0s' : '1s'} linear"
				></div>
				{#if canSeek && (seekThumbVisible || seekDragging)}
					<div
						class="absolute top-1/2 -translate-x-1/2 w-4 h-4 bg-primary rounded-full shadow transition-opacity duration-200 ease-out pointer-events-none {seekDragging ? '-translate-y-1/2 scale-110' : '-translate-y-1/2'}"
						style="left: {progress}%"
					></div>
				{/if}
			</div>
			<div class="flex justify-between mt-1 text-xs text-text-muted tabular-nums">
				<span>{formatTime(playerState.elapsed)}</span>
			<span>{formatTime(playerState.duration)}</span>
		</div>
		{/if}
	</div>

	<!-- Controls -->
	<div class="flex items-center gap-4 shrink-0">
		<!-- Shuffle: only with multiple tracks in queue -->
		{#if hasQueue}
			<button
				onclick={toggleShuffle}
				class="p-2 transition-[transform,color] duration-100 ease-out active:scale-[0.97] {shuffleOn ? 'text-primary' : 'text-text-muted hover:text-text'}"
				aria-label={shuffleOn ? t('player.shuffle_off') : t('player.shuffle_on')}
			>
				<svg class="w-5 h-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
					<polyline points="16 3 21 3 21 8"/>
					<line x1="4" y1="20" x2="21" y2="3"/>
					<polyline points="21 16 21 21 16 21"/>
					<line x1="15" y1="15" x2="21" y2="21"/>
					<line x1="4" y1="4" x2="9" y2="9"/>
				</svg>
			</button>
		{/if}

		<!-- Previous: hidden for live streams -->
		{#if !isLiveStream}
			<button
				onclick={() => player.previous()}
				disabled={playerState.playlist_position <= 0 && playerState.repeat_mode === 'off'}
				class="p-3 text-text-muted hover:text-text transition-[transform,color,opacity] duration-100 ease-out active:scale-[0.97] disabled:opacity-30 disabled:cursor-not-allowed"
				aria-label={t('player.previous')}
			>
				<svg class="w-8 h-8" viewBox="0 0 24 24" fill="currentColor">
					<path d="M6 6h2v12H6zm3.5 6 8.5 6V6z"/>
				</svg>
			</button>
		{/if}

		<!-- Play/Pause -->
		<button
			onclick={handleToggle}
			disabled={!canPlay}
			class="p-5 bg-primary hover:bg-primary-light rounded-full text-white transition-[transform,background-color,opacity] duration-100 ease-out active:scale-[0.97] shadow-lg disabled:opacity-40 disabled:cursor-not-allowed"
			aria-label={isPlaying ? t('player.pause') : t('player.play')}
		>
			{#if isPlaying}
				<svg class="w-10 h-10" viewBox="0 0 24 24" fill="currentColor">
					<path d="M6 19h4V5H6v14zm8-14v14h4V5h-4z"/>
				</svg>
			{:else}
				<svg class="w-10 h-10" viewBox="0 0 24 24" fill="currentColor">
					<path d="M8 5v14l11-7z"/>
				</svg>
			{/if}
		</button>

		<!-- Next: hidden for live streams -->
		{#if !isLiveStream}
			<button
				onclick={() => player.next()}
				disabled={isLastTrack && playerState.repeat_mode === 'off'}
				class="p-3 text-text-muted hover:text-text transition-[transform,color,opacity] duration-100 ease-out active:scale-[0.97] disabled:opacity-30 disabled:cursor-not-allowed"
				aria-label={t('player.next')}
			>
				<svg class="w-8 h-8" viewBox="0 0 24 24" fill="currentColor">
					<path d="M6 18l8.5-6L6 6zm10 0V6h2v12z"/>
				</svg>
			</button>
		{/if}

		<!-- Repeat: hidden for live streams, always available otherwise -->
		{#if !isLiveStream}
			<button
				onclick={() => player.repeat()}
				class="p-2 transition-[transform,color] duration-100 ease-out active:scale-[0.97] {playerState.repeat_mode !== 'off' ? 'text-primary' : 'text-text-muted hover:text-text'}"
				aria-label={t('player.repeat_aria')}
			>
				{#if playerState.repeat_mode === 'single'}
					<svg class="w-5 h-5" viewBox="0 0 24 24" fill="currentColor">
						<path d="M7 7h10v3l4-4-4-4v3H5v6h2V7zm10 10H7v-3l-4 4 4 4v-3h12v-6h-2v4z"/>
						<text x="12" y="15" text-anchor="middle" font-size="7" font-weight="bold">1</text>
					</svg>
				{:else if playerState.repeat_mode === 'all'}
					<svg class="w-5 h-5" viewBox="0 0 24 24" fill="currentColor">
						<path d="M7 7h10v3l4-4-4-4v3H5v6h2V7zm10 10H7v-3l-4 4 4 4v-3h12v-6h-2v4z"/>
					</svg>
				{:else}
					<svg class="w-5 h-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
						<polyline points="17 1 21 5 17 9"/>
						<path d="M3 11V9a4 4 0 0 1 4-4h14"/>
						<polyline points="7 23 3 19 7 15"/>
						<path d="M21 13v2a4 4 0 0 1-4 4H3"/>
					</svg>
				{/if}
			</button>
		{/if}
	</div>


	<!-- Volume with mute -->
	<div class="w-full max-w-sm shrink-0">
	<div class="flex items-center gap-3">
		<button
			onclick={toggleMute}
			class="shrink-0 -m-2 min-h-11 min-w-11 inline-flex items-center justify-center text-text-muted hover:text-text transition-[transform,color] duration-100 ease-out active:scale-[0.97]"
			aria-label={muted ? t('player.unmute') : t('player.mute')}
		>
			{#if muted || localVolume === 0}
				<svg class="w-5 h-5" viewBox="0 0 24 24" fill="currentColor">
					<path d="M16.5 12c0-1.77-1.02-3.29-2.5-4.03v2.21l2.45 2.45c.03-.2.05-.41.05-.63zm2.5 0c0 .94-.2 1.82-.54 2.64l1.51 1.51C20.63 14.91 21 13.5 21 12c0-4.28-2.99-7.86-7-8.77v2.06c2.89.86 5 3.54 5 6.71zM4.27 3L3 4.27 7.73 9H3v6h4l5 5v-6.73l4.25 4.25c-.67.52-1.42.93-2.25 1.18v2.06c1.38-.31 2.63-.95 3.69-1.81L19.73 21 21 19.73l-9-9L4.27 3zM12 4L9.91 6.09 12 8.18V4z"/>
				</svg>
			{:else if localVolume < 50}
				<svg class="w-5 h-5" viewBox="0 0 24 24" fill="currentColor">
					<path d="M3 9v6h4l5 5V4L7 9H3zm13.5 3c0-1.77-1.02-3.29-2.5-4.03v8.05c1.48-.73 2.5-2.25 2.5-4.02z"/>
				</svg>
			{:else}
				<svg class="w-5 h-5" viewBox="0 0 24 24" fill="currentColor">
					<path d="M3 9v6h4l5 5V4L7 9H3zm13.5 3c0-1.77-1.02-3.29-2.5-4.03v8.05c1.48-.73 2.5-2.25 2.5-4.02zM14 3.23v2.06c2.89.86 5 3.54 5 6.71s-2.11 5.85-5 6.71v2.06c4.01-.91 7-4.49 7-8.77s-2.99-7.86-7-8.77z"/>
				</svg>
			{/if}
		</button>
		<Slider
			value={localVolume}
			limit={playerState.volume_limit}
			describedBy="volume-limit-hint"
			label={t('player.volume')}
			onInput={(v) => (localVolume = v)}
			onDragStart={handleVolumeStart}
			onCommit={handleVolumeEnd}
		/>
		<span class="text-xs text-text-muted w-8 text-right tabular-nums">{localVolume}</span>
	</div>
	<!-- Always there, empty without a limit: the hint appearing must not move the page. -->
	<p id="volume-limit-hint" class="h-4 text-xs text-text-muted text-center">
		{#if playerState.volume_limit < 100}{t('player.volume_limit', { value: playerState.volume_limit })}{/if}
	</p>
	</div>

	<!-- Audio output toggle -->
	{#if outputs.length > 1}
		<div class="w-full max-w-sm flex justify-center shrink-0">
			<button
				onclick={toggleBrowserAudio}
				disabled={browserLoading}
				class="flex items-center gap-2 px-3 py-1.5 rounded-full text-xs transition-[transform,background-color,color,opacity] duration-100 ease-out active:scale-[0.97] {browserPlaying ? 'bg-primary text-white' : 'bg-surface-light text-text-muted hover:text-text'} {browserLoading ? 'opacity-70' : ''}"
			>
				{#if browserLoading}
					<div class="w-4 h-4 border-2 border-current border-t-transparent rounded-full animate-spin"></div>
					{t('player.connecting')}
				{:else}
					<svg class="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
						{#if browserPlaying}
							<rect x="5" y="2" width="14" height="20" rx="2" ry="2"/>
							<line x1="12" y1="18" x2="12" y2="18.01"/>
						{:else}
							<path d="M3 9v6h4l5 5V4L7 9H3z"/>
							<line x1="12" y1="9" x2="12" y2="15"/>
						{/if}
					</svg>
					{browserPlaying ? t('player.browser_audio_on') : t('player.browser_audio_off')}
				{/if}
			</button>
		</div>
	{/if}

</div>

<style>
	/* Sleep-menu entry: origin-aware scale + fade via @starting-style.
	   Transition beats a keyframe when the menu can be toggled rapidly.
	   Menu now lives in-flow inside a flex-col items-center wrapper, so
	   horizontal centering is handled by the parent — no translateX here. */
	.sleep-menu {
		transform-origin: top center;
		opacity: 1;
		transform: scale(1);
		transition: opacity 180ms cubic-bezier(0.23, 1, 0.32, 1), transform 180ms cubic-bezier(0.23, 1, 0.32, 1);
	}
	@starting-style {
		.sleep-menu {
			opacity: 0;
			transform: scale(0.95);
		}
	}
	@media (prefers-reduced-motion: reduce) {
		.sleep-menu {
			transition: opacity 150ms ease-out;
			transform: none;
		}
		@starting-style {
			.sleep-menu {
				transform: none;
			}
		}
	}

	/* Flying "+N" bubble shown when the user extends the sleep timer.
	   Starts above the pill, drops down as it shrinks, and fades out right
	   as it "hits" the remaining-time text — timed against the scale-up
	   flash driven by `sleepBumping` in the component. */
	.sleep-bump {
		animation: sleep-bump-drop 700ms cubic-bezier(0.34, 1.1, 0.64, 1) forwards;
		will-change: transform, opacity;
		font-size: 0.95rem;
		line-height: 1;
		top: -0.75rem;
	}
	@keyframes sleep-bump-drop {
		0%   { transform: translate(-50%, -0.6rem) scale(1.4); opacity: 0; }
		18%  { transform: translate(-50%, -0.3rem) scale(1.4); opacity: 1; }
		55%  { transform: translate(-50%,  0.3rem) scale(1.0); opacity: 0.95; }
		80%  { transform: translate(-50%,  0.6rem) scale(0.7); opacity: 0.55; }
		100% { transform: translate(-50%,  0.8rem) scale(0.4); opacity: 0; }
	}
	@media (prefers-reduced-motion: reduce) {
		.sleep-bump {
			animation: sleep-bump-fade 450ms ease-out forwards;
		}
		@keyframes sleep-bump-fade {
			0%   { opacity: 0; }
			20%  { opacity: 1; }
			100% { opacity: 0; }
		}
	}
</style>

