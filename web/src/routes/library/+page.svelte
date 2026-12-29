<script lang="ts">
	import { t } from '$lib/i18n';
	import Segmented from '$lib/components/ui/Segmented.svelte';
	import { ApiError, library, streams, playlistsApi, type MediaFolder, type RadioStation, type PodcastInfo, type PlaylistSummary } from '$lib/api';
	import { getPlayerState } from '$lib/stores/player.svelte';
	import { isBackendOffline, isStorageCritical, isStorageLow, getHealth } from '$lib/stores/health.svelte';
	import HealthBanner from '$lib/components/HealthBanner.svelte';
	import Spinner from '$lib/components/Spinner.svelte';
	import OfflineState from '$lib/components/OfflineState.svelte';
	import FolderTab from '$lib/components/library/FolderTab.svelte';
	import RadioTab from '$lib/components/library/RadioTab.svelte';
	import PodcastTab from '$lib/components/library/PodcastTab.svelte';
	import PlaylistTab from '$lib/components/library/PlaylistTab.svelte';
	import SearchBar from '$lib/components/library/SearchBar.svelte';
	import { librarySearch, normalizeForSearch } from '$lib/stores/librarySearch.svelte';
	import { onMount } from 'svelte';

	const playerState = $derived(getPlayerState());
	const isPlaying = $derived(playerState.state === 'playing');

	type Tab = 'folders' | 'radio' | 'podcasts' | 'playlists';
	let tab = $state<Tab>('folders');
	let error = $state('');

	// No timer on this one. Everything that lands here is an action that did not
	// happen (a delete, an upload, a load) -- a message about it is worth
	// nothing if it leaves before the parent has looked up. It goes away when
	// dismissed or when the same kind of request works again.

	// Data loaded at page level, passed to tabs
	let folders = $state<MediaFolder[]>([]);
	let stations = $state<RadioStation[]>([]);
	let podcasts = $state<PodcastInfo[]>([]);
	let allPlaylists = $state<PlaylistSummary[]>([]);
	let loadingFolders = $state(true);
	let loadingRadio = $state(true);
	let loadingPodcasts = $state(true);
	let loadingPlaylists = $state(true);

	onMount(() => { loadFolders(); loadRadio(); loadPodcasts(); loadPlaylists(); });

	// Kein String(e) als Rueckfall: bei allem, was keine ApiError ist (ein TypeError
	// etwa), stand sonst roher Entwicklertext in der Bibliothek.
	// Who put the message there. A load that works again clears its own message
	// and only its own -- while every loader cleared the band, the radio list
	// (which loads at the same moment and succeeds) wiped the folder error
	// before anyone could read it.
	let errorFrom = $state('');
	function setError(e: unknown, from: string) {
		if (isBackendOffline()) return;
		error = e instanceof ApiError ? e.userMessage : t('error.load_failed');
		errorFrom = from;
	}
	// A 'tab' message is cleared too: a tab reports its failure and reloads
	// once the next attempt worked. Without that, "name already taken" stood
	// above the folder that had just been created -- the 5 s timer used to
	// take it away.
	function clearError(from: string) {
		if (errorFrom === from || errorFrom === 'tab') { error = ''; errorFrom = ''; }
	}
	function onError(msg: string) { error = msg; errorFrom = 'tab'; }

	/** Reiterbeschriftung, bei einer Suche mit der Trefferzahl dahinter. */
	function tabLabel(name: string, hits: number) { return isSearching ? `${name} (${hits})` : name; }
	async function loadFolders() { loadingFolders = true; try { folders = await library.folders(); clearError('folders'); } catch (e) { setError(e, 'folders'); } finally { loadingFolders = false; } }
	async function loadRadio() { loadingRadio = true; try { stations = await streams.listRadio(); clearError('radio'); } catch (e) { setError(e, 'radio'); } finally { loadingRadio = false; } }
	async function loadPodcasts() { loadingPodcasts = true; try { podcasts = await streams.listPodcasts(); clearError('podcasts'); } catch (e) { setError(e, 'podcasts'); } finally { loadingPodcasts = false; } }
	async function loadPlaylists() { loadingPlaylists = true; try { allPlaylists = await playlistsApi.list(); clearError('playlists'); } catch (e) { setError(e, 'playlists'); } finally { loadingPlaylists = false; } }

	// Normalized search query shared with every tab via the librarySearch store.
	// The tabs own the actual filter logic; the page only needs a cheap name-based
	// counter per tab for the badge count shown in the tab labels. For FolderTab
	// this is a lower bound — it additionally matches on track titles once its
	// lazy cache is populated; the badge stays accurate for the common case where
	// the folder name matches and avoids pre-fetching tracks on the page level.
	const normalizedQuery = $derived(normalizeForSearch(librarySearch.query.trim()));
	const isSearching = $derived(normalizedQuery.length > 0);
	const folderHits = $derived(
		isSearching
			? folders.filter((f) => normalizeForSearch(f.name).includes(normalizedQuery)).length
			: 0,
	);
	const radioHits = $derived(
		isSearching
			? stations.filter((s) => normalizeForSearch(s.name).includes(normalizedQuery)).length
			: 0,
	);
	const podcastHits = $derived(
		isSearching
			? podcasts.filter((p) => normalizeForSearch(p.name).includes(normalizedQuery)).length
			: 0,
	);
	const playlistHits = $derived(
		isSearching
			? allPlaylists.filter((p) => normalizeForSearch(p.name).includes(normalizedQuery)).length
			: 0,
	);
	const totalHits = $derived(folderHits + radioHits + podcastHits + playlistHits);
</script>

<!--
  UNIFIED ROW PATTERN (shared snippets passed to tabs):
  [ play circle ]  [ thumb ]  Title + Subtitle + Duration  [ chevron ]
-->

<!--
  The three controls below stay hand-written on purpose. Button covers
  rectangular labelled buttons; these are a round 40 px play circle with a
  playing/paused state, a row chevron, and a small dismiss cross. Forcing them
  through Button would mean a 44 px rounded-lg rectangle in every list row.
  The reasoning is in Button.svelte.
-->
{#snippet playCircle(onclick: () => void, disabled?: boolean, nowActive?: boolean)}
	{@const showPause = nowActive && isPlaying}
	<button {onclick} class="touch-active w-10 h-10 rounded-full flex items-center justify-center flex-shrink-0 transition-colors {disabled ? 'opacity-30' : ''} {showPause ? 'bg-primary text-white' : nowActive ? 'bg-primary/20 text-primary' : 'bg-primary/10 hover:bg-primary/20 text-primary'}" {disabled} aria-label={showPause ? t('player.pause_aria') : t('player.play_aria')}>
		{#if showPause}
			<svg class="w-5 h-5" viewBox="0 0 24 24" fill="currentColor"><rect x="6" y="4" width="4" height="16"/><rect x="14" y="4" width="4" height="16"/></svg>
		{:else}
			<svg class="w-5 h-5 ml-0.5" viewBox="0 0 24 24" fill="currentColor"><path d="M8 5v14l11-7z"/></svg>
		{/if}
	</button>
{/snippet}

{#snippet chevron(expanded: boolean, onclick: () => void)}
	<!-- One snippet, every row of all four tabs: a name and the open/closed
	     state here reach the whole library at once. p-2 puts the 16 px icon on
	     a 32 px target, above the 24 px minimum it sat exactly on. -->
	<button
		{onclick}
		class="p-2"
		aria-expanded={expanded}
		aria-label={expanded ? t('library.collapse_row') : t('library.expand_row')}
	>
		<svg class="w-4 h-4 text-text-muted transition-transform {expanded ? 'rotate-180' : ''}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M6 9l6 6 6-6"/></svg>
	</button>
{/snippet}

<div class="p-4">
	<h1 class="text-xl font-bold mb-4">{t('library.title')}</h1>

	{#if isStorageCritical()}
		<div class="mb-4"><HealthBanner type="error" message={t('health.storage_critical')} /></div>
	{:else if isStorageLow()}
		<div class="mb-4"><HealthBanner type="warning" message={t('health.storage_low', { free_mb: getHealth()?.storage.free_mb ?? 0 })} /></div>
	{/if}

	<!--
		Sticky region: SearchBar + tab navigation stay visible while the list below
		scrolls. z-10 sits below the global health-banner bar (z-20 in +layout.svelte).
		`bg-surface/95 backdrop-blur` keeps the rows behind visually muted while
		still readable during fast scroll. The `-mx-4 px-4` cancels the page padding
		so the blurred background extends edge-to-edge, preventing a seam at the
		left/right during scroll.
	-->
	<div class="sticky top-0 z-10 -mx-4 px-4 pt-1 bg-surface/95 backdrop-blur">
		<SearchBar
			value={librarySearch.query}
			oninput={(v) => librarySearch.setQuery(v)}
		/>

		{#if isSearching}
			<!--
				Screen-reader-only live region that announces how many matches the
				current query turned up across all tabs. Visual match counts are
				baked into each tab label via the (N) badge below.
			-->
			<p class="sr-only" aria-live="polite">
				{t('library.search_hits_aria', { count: totalHits, query: librarySearch.query })}
			</p>
		{/if}

		<!--
			The match count rides in the label instead of a separate badge: Segmented
			takes a plain string, and a screen reader then reads "Ordner (3)" as one
			name rather than announcing a loose number after the choice.
		-->
		<div class="mb-4">
			<Segmented
				variant="tabs"
				label={t('content.tabs_aria')}
				value={tab}
				onChange={(next) => (tab = next)}
				options={[
					{ id: 'folders' as Tab, icon: 'folder', label: tabLabel(t('content.tab_folders'), folderHits) },
					{ id: 'radio' as Tab, icon: 'radio', label: tabLabel(t('content.tab_radio'), radioHits) },
					{ id: 'podcasts' as Tab, icon: 'podcast', label: tabLabel(t('content.tab_podcasts'), podcastHits) },
					{ id: 'playlists' as Tab, icon: 'playlist', label: tabLabel(t('content.tab_playlists'), playlistHits) },
				]}
			/>
		</div>
	</div>

	<!-- The region stays in the page and only its content changes: a live
	     region that appears together with its text is often not read out at
	     all. empty:hidden keeps it from taking space while it is empty. -->
	<div role="alert" class="mb-3 empty:hidden empty:mb-0">
		{#if error}
			<HealthBanner
				type="error"
				message={error}
				actionLabel={t('content.close_form')}
				onAction={() => (error = '')}
			/>
		{/if}
	</div>

	{#if tab === 'folders'}
		{#if loadingFolders}
			<div class="flex justify-center py-12"><Spinner /></div>
		{:else if isBackendOffline() && folders.length === 0}
			<OfflineState onRetry={loadFolders} />
		{:else}
			<FolderTab {folders} {onError} onReloadFolders={loadFolders} {playCircle} {chevron} />
		{/if}
	{:else if tab === 'radio'}
		{#if loadingRadio}
			<div class="flex justify-center py-12"><Spinner /></div>
		{:else if isBackendOffline() && stations.length === 0}
			<OfflineState onRetry={loadRadio} />
		{:else}
			<RadioTab {stations} {onError} onReloadRadio={loadRadio} {playCircle} {chevron} />
		{/if}
	{:else if tab === 'podcasts'}
		{#if loadingPodcasts}
			<div class="flex justify-center py-12"><Spinner /></div>
		{:else if isBackendOffline() && podcasts.length === 0}
			<OfflineState onRetry={loadPodcasts} />
		{:else}
			<PodcastTab {podcasts} {onError} onReloadPodcasts={loadPodcasts} {playCircle} {chevron} />
		{/if}
	{:else if tab === 'playlists'}
		{#if loadingPlaylists}
			<div class="flex justify-center py-12"><Spinner /></div>
		{:else if isBackendOffline() && allPlaylists.length === 0}
			<OfflineState onRetry={loadPlaylists} />
		{:else}
			<PlaylistTab {allPlaylists} {folders} {onError} onReloadPlaylists={loadPlaylists} {playCircle} {chevron} />
		{/if}
	{/if}
</div>
