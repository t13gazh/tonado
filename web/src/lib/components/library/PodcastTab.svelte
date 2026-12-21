<script lang="ts">
	import { askConfirm } from '$lib/stores/confirm.svelte';
	import { t } from '$lib/i18n';
	import Button from '$lib/components/ui/Button.svelte';
	import TextField from '$lib/components/ui/TextField.svelte';
	import SortSelect from '$lib/components/ui/SortSelect.svelte';
	import EmptyState from '$lib/components/ui/EmptyState.svelte';
	import { streams, player, type PodcastInfo } from '$lib/api';
	import { getPlayerState } from '$lib/stores/player.svelte';
	import { canManageLibrary, isParentPinSet } from '$lib/stores/auth.svelte';
	import CoverArt from '$lib/components/CoverArt.svelte';
	import LoginSheet from '$lib/components/LoginSheet.svelte';
	import Spinner from '$lib/components/Spinner.svelte';
	import { librarySearch, normalizeForSearch } from '$lib/stores/librarySearch.svelte';
	import { goto } from '$app/navigation';
	import type { Snippet } from 'svelte';

	interface Props {
		podcasts: PodcastInfo[];
		onError: (msg: string) => void;
		onReloadPodcasts: () => Promise<void>;
		playCircle: Snippet<[onclick: () => void, disabled?: boolean, nowActive?: boolean]>;
		chevron: Snippet<[expanded: boolean, onclick: () => void]>;
	}

	// Thumbnail snippet was dropped when CoverArt replaced the generic icon
	// placeholders (commit de38552). Only FolderTab still renders a thumbnail.
	let { podcasts, onError, onReloadPodcasts, playCircle, chevron }: Props = $props();

	// Sort mode (persisted). Podcasts have no added_at column; id DESC is a
	// stable proxy for "newly added". "episodes" = descending episode count.
	type SortMode = 'alpha' | 'recent' | 'episodes';
	const SORT_STORAGE_KEY = 'tonado.library.podcast_sort';
	const VALID_SORT_MODES: readonly SortMode[] = ['alpha', 'recent', 'episodes'] as const;

	function loadSortMode(): SortMode {
		if (typeof localStorage === 'undefined') return 'alpha';
		const stored = localStorage.getItem(SORT_STORAGE_KEY);
		return VALID_SORT_MODES.includes(stored as SortMode) ? (stored as SortMode) : 'alpha';
	}

	let sortMode = $state<SortMode>(loadSortMode());
	let radioRefs = $state<Record<SortMode, HTMLButtonElement | null>>({
		alpha: null,
		recent: null,
		episodes: null,
	});

	function setSortMode(mode: SortMode): void {
		sortMode = mode;
		if (typeof localStorage !== 'undefined') {
			localStorage.setItem(SORT_STORAGE_KEY, mode);
		}
	}


	// Shared library search — sticky bar on the page feeds this via librarySearch.
	const searchQuery = $derived(librarySearch.query);
	const normalizedQuery = $derived(normalizeForSearch(searchQuery.trim()));
	const isSearching = $derived(normalizedQuery.length > 0);

	// Filter by podcast name only — episode titles are loaded lazily on expand,
	// so including them would force an N×feed pre-fetch for every keystroke on
	// a Pi Zero W (same cost constraint as FolderTab documents).
	const sortedPodcasts = $derived.by(() => {
		const searched = isSearching
			? podcasts.filter((p) => normalizeForSearch(p.name).includes(normalizedQuery))
			: podcasts;
		const arr = [...searched];
		if (sortMode === 'recent') {
			arr.sort((a, b) => b.id - a.id);
		} else if (sortMode === 'episodes') {
			arr.sort((a, b) => (b.episode_count ?? 0) - (a.episode_count ?? 0));
		} else {
			arr.sort((a, b) => a.name.localeCompare(b.name, undefined, { sensitivity: 'base' }));
		}
		return arr;
	});

	const playerState = $derived(getPlayerState());
	const nowPlayingUri = $derived(playerState.current_uri);
	const isPlaying = $derived(playerState.state === 'playing');

	let showAddPodcast = $state(false);
	let newPodcastName = $state('');
	let newPodcastUrl = $state('');
	let nameError = $state('');
	let urlError = $state('');
	let expandedPodcast = $state<number | null>(null);
	let podcastEpisodes = $state<{ title: string; audio_url: string; published: string | null; duration: string | null; image_url?: string | null }[]>([]);
	let loadingEpisodes = $state(false);

	// Login sheet state
	let loginSheetOpen = $state(false);
	let pendingAction = $state<(() => void | Promise<void>) | null>(null);

	function requireAuth(action: () => void | Promise<void>) {
		if (canManageLibrary() || !isParentPinSet()) {
			action();
			return;
		}
		pendingAction = action;
		loginSheetOpen = true;
	}

	function onLoginSuccess() {
		loginSheetOpen = false;
		if (pendingAction) {
			pendingAction();
			pendingAction = null;
		}
	}

	function onLoginClose() {
		loginSheetOpen = false;
		pendingAction = null;
	}

	function formatDate(dateStr: string): string {
		const d = new Date(dateStr);
		if (isNaN(d.getTime())) return dateStr;
		return d.toLocaleDateString('de-DE', { day: '2-digit', month: '2-digit', year: 'numeric' });
	}

	function formatDuration(dur: string | null): string | null {
		if (!dur) return null;
		// Already "HH:MM:SS" or "MM:SS"
		if (dur.includes(':')) {
			const parts = dur.split(':').map(Number);
			if (parts.length === 3) {
				const [h, m] = parts;
				return h > 0 ? t('general.duration_hours', { h, m }) : t('general.duration_minutes', { m });
			}
			return t('general.duration_minutes', { m: parts[0] });
		}
		// Seconds as string
		const sec = parseInt(dur, 10);
		if (isNaN(sec)) return null;
		const m = Math.floor(sec / 60);
		const h = Math.floor(m / 60);
		return h > 0 ? t('general.duration_hours', { h, m: m % 60 }) : t('general.duration_minutes', { m });
	}

	function isNowPlaying(path: string): boolean {
		return nowPlayingUri === path;
	}

	function isValidUrl(url: string): boolean {
		try { const u = new URL(url); return u.protocol === 'http:' || u.protocol === 'https:'; }
		catch { return false; }
	}

	// Blocking form errors sit at the field they belong to, not in the page's
	// notice band: the band scrolls away and says nothing about which field.
	async function addPodcast() {
		nameError = '';
		urlError = '';
		if (!newPodcastName.trim()) nameError = t('content.name_required');
		if (!newPodcastUrl.trim()) urlError = t('content.url_required');
		else if (!isValidUrl(newPodcastUrl)) urlError = t('content.radio_url_invalid');
		if (nameError || urlError) return;
		try {
			await streams.addPodcast(newPodcastName.trim(), newPodcastUrl.trim());
			newPodcastName = ''; newPodcastUrl = ''; nameError = ''; showAddPodcast = false;
			await onReloadPodcasts();
			// Wie im Radio-Reiter: der Fehlschlag bleibt am offenen Formular.
		} catch { nameError = t('error.create_failed'); }
	}

	async function removePodcast(id: number, name: string) {
		const ok = await askConfirm({
			title: t('library.confirm_delete_podcast_title', { name }),
			confirmLabel: t('general.delete'),
			cancelLabel: t('general.cancel'),
			destructive: true,
		});
		if (!ok) return;
		try {
			await streams.deletePodcast(id);
			expandedPodcast = null; podcastEpisodes = [];
			await onReloadPodcasts();
		} catch { onError(t('error.delete_failed')); }
	}

	async function playPodcastEpisode(index: number) {
		if (podcastEpisodes.length === 0) return;
		const urls = podcastEpisodes.map(e => e.audio_url);
		try {
			await player.playUrls(urls, index);
			goto('/');
		} catch { onError(t('error.play_failed')); }
	}

	async function togglePodcast(id: number) {
		if (expandedPodcast === id) { expandedPodcast = null; podcastEpisodes = []; return; }
		expandedPodcast = id; loadingEpisodes = true;
		try { podcastEpisodes = await streams.episodes(id); } catch { podcastEpisodes = []; }
		finally { loadingEpisodes = false; }
	}
</script>

<div class="flex items-center justify-between gap-2 mb-3">
	{#if showAddPodcast}
		<Button variant="ghost" onclick={() => { showAddPodcast = false; nameError = ''; urlError = ''; }}>
			{t('content.close_form')}
		</Button>
	{:else}
		<Button variant="link" onclick={() => requireAuth(() => { showAddPodcast = true; })}>
			+ {t('content.podcast_add')}
		</Button>
	{/if}
	<SortSelect
		label={t('library.sort_label')}
		value={sortMode}
		onChange={setSortMode}
		options={[{ id: 'alpha', label: t('library.sort_alpha') }, { id: 'recent', label: t('library.sort_recent') }, { id: 'episodes', label: t('library.sort_episodes') }]}
	/>
</div>
{#if showAddPodcast}
	<div class="flex flex-col gap-2 mb-4 p-3 bg-surface-light rounded-xl">
		<TextField
			id="podcast-name"
			label={t('content.podcast_name')}
			bind:value={newPodcastName}
			error={nameError || null}
		/>
		<TextField
			id="podcast-url"
			type="url"
			label={t('content.podcast_url')}
			hint={t('content.address_hint')}
			bind:value={newPodcastUrl}
			error={urlError || null}
		/>
		<div class="self-end">
			<Button onclick={() => requireAuth(addPodcast)}>{t('general.save')}</Button>
		</div>
	</div>
{/if}
{#if podcasts.length === 0}
	<EmptyState title={t('library.no_podcasts')} body={t('library.no_podcasts_hint')} />
{:else if sortedPodcasts.length === 0}
	<!-- Search filtered out every podcast; distinct from the "no podcasts at all" state. -->
	<EmptyState title={t('library.search_no_results', { query: searchQuery })} />
{:else}
	<div class="flex flex-col gap-2">
		{#each sortedPodcasts as podcast (podcast.id)}
			{@const expanded = expandedPodcast === podcast.id}
			<div class="bg-surface-light rounded-xl overflow-hidden">
				<div class="flex items-center gap-2 p-3 transition-colors hover:bg-surface-lighter/40">
					{@render playCircle(async () => {
						if (expandedPodcast !== podcast.id) await togglePodcast(podcast.id);
						if (podcastEpisodes.length > 0) await playPodcastEpisode(0);
					})}
					<!--
					  Podcast show cover: backend exposes `logo_url` (nullable).
					  CoverArt falls back to the gradient + initial when the URL
					  errors or is absent.
					-->
					<div class="w-10 h-10 flex-shrink-0">
						<CoverArt src={podcast.logo_url ?? undefined} title={podcast.name} size="sm" />
					</div>
					<!-- A clickable row, not a button: see the note in Button.svelte. -->
					<button onclick={() => togglePodcast(podcast.id)} class="flex-1 min-w-0 text-left">
						<p class="text-sm font-medium text-text truncate">{podcast.name}</p>
						<p class="text-xs text-text-muted">{t('library.episodes', { count: podcast.episode_count })}</p>
					</button>
					{@render chevron(expanded, () => togglePodcast(podcast.id))}
				</div>
				{#if expanded}
					<div class="px-3 pb-3 border-t border-surface-lighter">
						{#if loadingEpisodes}
							<div class="flex justify-center py-4"><Spinner size="sm" /></div>
						{:else if podcastEpisodes.length > 0}
							<div class="flex flex-col">
								{#each podcastEpisodes as ep, i}
									<!-- Episode rows are rows too: they already keep the
									     44 px minimum by hand (min-h-11). -->
									<button
										onclick={() => playPodcastEpisode(i)}
										class="flex items-center gap-2 py-2 text-left min-h-11 {i > 0 ? 'border-t border-surface-lighter/50' : ''}"
									>
										<span class="w-5 flex-shrink-0 flex items-center justify-center">
											{#if isNowPlaying(ep.audio_url) && isPlaying}
												<svg class="w-3.5 h-3.5 text-primary" viewBox="0 0 24 24" fill="currentColor"><rect x="6" y="4" width="4" height="16"/><rect x="14" y="4" width="4" height="16"/></svg>
											{:else}
												<svg class="w-3.5 h-3.5 text-text-muted" viewBox="0 0 24 24" fill="currentColor"><path d="M8 5v14l11-7z"/></svg>
											{/if}
										</span>
										<!--
										  Episode row cover: prefer the episode-specific
										  `<itunes:image>` if the feed provided one, otherwise
										  fall back to the show's `logo_url`. CoverArt handles
										  its own gradient-initial fallback when both are missing
										  or error out.
										-->
										<div class="w-8 h-8 flex-shrink-0">
											<CoverArt src={ep.image_url ?? podcast.logo_url ?? undefined} title={ep.title} size="sm" />
										</div>
										<span class="flex-1 min-w-0">
											<span class="text-xs block truncate {isNowPlaying(ep.audio_url) ? 'text-primary font-medium' : 'text-text'}">{ep.title}</span>
											<!-- tabular-nums: date and running time are digits in a
											     list; without it the columns of neighbouring rows
											     sit at different widths. -->
											<span class="text-2xs text-text-muted tabular-nums">
												{#if ep.published}{formatDate(ep.published)}{/if}{#if ep.published && formatDuration(ep.duration)}{' · '}{/if}{#if formatDuration(ep.duration)}{formatDuration(ep.duration)}{/if}
											</span>
										</span>
									</button>
								{/each}
							</div>
						{:else}
							<p class="text-xs text-text-muted py-2">{t('library.no_episodes')}</p>
						{/if}
						<div class="mt-2 pt-2 border-t border-surface-lighter">
							<Button
								variant="ghost-danger"
								size="sm"
								onclick={() => requireAuth(() => removePodcast(podcast.id, podcast.name))}
							>
								{t('library.delete_podcast')}
							</Button>
						</div>
					</div>
				{/if}
			</div>
		{/each}
	</div>
{/if}

<LoginSheet open={loginSheetOpen} onSuccess={onLoginSuccess} onClose={onLoginClose} />
