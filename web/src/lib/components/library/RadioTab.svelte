<script lang="ts">
	import { askConfirm } from '$lib/stores/confirm.svelte';
	import { t } from '$lib/i18n';
	import Button from '$lib/components/ui/Button.svelte';
	import TextField from '$lib/components/ui/TextField.svelte';
	import SortSelect from '$lib/components/ui/SortSelect.svelte';
	import EmptyState from '$lib/components/ui/EmptyState.svelte';
	import { streams, player, type RadioStation } from '$lib/api';
	import { getPlayerState } from '$lib/stores/player.svelte';
	import { canManageLibrary, isParentPinSet } from '$lib/stores/auth.svelte';
	import CoverArt from '$lib/components/CoverArt.svelte';
	import LoginSheet from '$lib/components/LoginSheet.svelte';
	import { librarySearch, normalizeForSearch } from '$lib/stores/librarySearch.svelte';
	import { goto } from '$app/navigation';
	import type { Snippet } from 'svelte';

	interface Props {
		stations: RadioStation[];
		onError: (msg: string) => void;
		onReloadRadio: () => Promise<void>;
		playCircle: Snippet<[onclick: () => void, disabled?: boolean, nowActive?: boolean]>;
		chevron: Snippet<[expanded: boolean, onclick: () => void]>;
	}

	// Thumbnail snippet was dropped when CoverArt replaced the generic icon
	// placeholders (commit de38552). Only FolderTab still renders a thumbnail.
	let { stations, onError, onReloadRadio, playCircle, chevron }: Props = $props();

	// Sort mode (persisted). Radio has no created_at column; use id DESC as
	// a proxy for "newest first" (AUTOINCREMENT is monotonic). Only two options
	// — no duration or episode count makes sense for live streams.
	type SortMode = 'alpha' | 'recent';
	const SORT_STORAGE_KEY = 'tonado.library.radio_sort';
	const VALID_SORT_MODES: readonly SortMode[] = ['alpha', 'recent'] as const;

	function loadSortMode(): SortMode {
		if (typeof localStorage === 'undefined') return 'alpha';
		const stored = localStorage.getItem(SORT_STORAGE_KEY);
		return VALID_SORT_MODES.includes(stored as SortMode) ? (stored as SortMode) : 'alpha';
	}

	let sortMode = $state<SortMode>(loadSortMode());
	let radioRefs = $state<Record<SortMode, HTMLButtonElement | null>>({
		alpha: null,
		recent: null,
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

	// Filter by station name, then sort. Station URLs deliberately do not
	// participate in search: they are technical identifiers the user never
	// types / expects to match against.
	const sortedStations = $derived.by(() => {
		const searched = isSearching
			? stations.filter((s) => normalizeForSearch(s.name).includes(normalizedQuery))
			: stations;
		const arr = [...searched];
		if (sortMode === 'recent') {
			arr.sort((a, b) => b.id - a.id);
		} else {
			arr.sort((a, b) => a.name.localeCompare(b.name, undefined, { sensitivity: 'base' }));
		}
		return arr;
	});

	const playerState = $derived(getPlayerState());
	const nowPlayingUri = $derived(playerState.current_uri);
	const isPlaying = $derived(playerState.state === 'playing');

	let showAddStation = $state(false);
	let newStationName = $state('');
	let newStationUrl = $state('');
	let nameError = $state('');
	let urlError = $state('');
	let expandedRadio = $state<number | null>(null);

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

	function isNowPlaying(path: string): boolean {
		return nowPlayingUri === path;
	}

	async function playContent(url: string) {
		try {
			if (isNowPlaying(url)) {
				await player.toggle();
				return;
			}
			await player.playUrl(url);
			goto('/');
		} catch { onError(t('error.play_failed')); }
	}

	function isValidUrl(url: string): boolean {
		try { const u = new URL(url); return u.protocol === 'http:' || u.protocol === 'https:'; }
		catch { return false; }
	}

	// Blocking form errors sit at the field they belong to, not in the page's
	// notice band: the band scrolls away and says nothing about which field.
	async function addStation() {
		nameError = '';
		urlError = '';
		if (!newStationName.trim()) nameError = t('content.name_required');
		if (!newStationUrl.trim()) urlError = t('content.url_required');
		else if (!isValidUrl(newStationUrl)) urlError = t('content.radio_url_invalid');
		if (nameError || urlError) return;
		try {
			await streams.addRadio(newStationName.trim(), newStationUrl.trim());
			newStationName = ''; newStationUrl = ''; nameError = ''; showAddStation = false;
			await onReloadRadio();
			// Auch der Fehlschlag der Box bleibt am Formular: es steht offen und
			// wartet, und das Hinweisband oben loescht sich nach fuenf Sekunden.
		} catch { nameError = t('error.create_failed'); }
	}

	async function removeStation(id: number, name: string) {
		const ok = await askConfirm({
			title: t('library.confirm_delete_station_title', { name }),
			confirmLabel: t('general.delete'),
			cancelLabel: t('general.cancel'),
			destructive: true,
		});
		if (!ok) return;
		try {
			await streams.deleteRadio(id);
			expandedRadio = null;
			await onReloadRadio();
		} catch { onError(t('error.delete_failed')); }
	}
</script>

<div class="flex items-center justify-between gap-2 mb-3">
	{#if showAddStation}
		<Button variant="ghost" onclick={() => { showAddStation = false; nameError = ''; urlError = ''; }}>
			{t('content.close_form')}
		</Button>
	{:else}
		<Button variant="link" onclick={() => requireAuth(() => { showAddStation = true; })}>
			+ {t('content.radio_add')}
		</Button>
	{/if}
	<SortSelect
		label={t('library.sort_label')}
		value={sortMode}
		onChange={setSortMode}
		options={[{ id: 'alpha', label: t('library.sort_alpha') }, { id: 'recent', label: t('library.sort_recent') }]}
	/>
</div>
{#if showAddStation}
	<div class="flex flex-col gap-2 mb-4 p-3 bg-surface-light rounded-xl">
		<TextField
			id="radio-name"
			label={t('content.radio_name')}
			bind:value={newStationName}
			error={nameError || null}
		/>
		<TextField
			id="radio-url"
			type="url"
			label={t('content.radio_url')}
			hint={t('content.address_hint')}
			bind:value={newStationUrl}
			error={urlError || null}
		/>
		<div class="self-end">
			<Button onclick={() => requireAuth(addStation)}>{t('general.save')}</Button>
		</div>
	</div>
{/if}
{#if stations.length === 0}
	<EmptyState title={t('library.no_stations')} body={t('library.no_stations_hint')} />
{:else if sortedStations.length === 0}
	<!-- Empty state when a search query filters everything out; distinct from
	     the "no stations at all" state above. -->
	<EmptyState title={t('library.search_no_results', { query: searchQuery })} />
{:else}
	<div class="flex flex-col gap-2">
		{#each sortedStations as station (station.id)}
			{@const expanded = expandedRadio === station.id}
			<div class="bg-surface-light rounded-xl overflow-hidden">
				<div class="flex items-center gap-2 p-3 transition-colors hover:bg-surface-lighter/40">
					{@render playCircle(() => playContent(station.url), false, isNowPlaying(station.url))}
					<!--
					  Radio station logo: `logo_url` is populated for preset stations
					  (kinder/allgemein catalog) and may be null for custom streams.
					  CoverArt falls back to gradient + initial for missing logos.
					  Audio-stream covers are never auto-generated — no endpoint call.
					-->
					<div class="w-10 h-10 flex-shrink-0">
						<CoverArt src={station.logo_url ?? undefined} title={station.name} size="sm" />
					</div>
					<!-- A clickable row, not a button: see the note in Button.svelte. -->
					<button onclick={() => (expandedRadio = expanded ? null : station.id)} class="flex-1 min-w-0 text-left">
						<p class="text-sm font-medium text-text truncate">{station.name}</p>
						<p class="text-xs text-text-muted">{station.category === 'kinder' ? t('library.station_kinder') : station.category === 'allgemein' ? t('library.station_general') : t('library.station_custom')}</p>
					</button>
					{@render chevron(expanded, () => (expandedRadio = expanded ? null : station.id))}
				</div>
				{#if expanded}
					<div class="px-3 pb-3 border-t border-surface-lighter">
						<p class="text-2xs text-text-muted font-mono py-2 truncate">{station.url}</p>
							<Button
							variant="ghost-danger"
							size="sm"
							onclick={() => requireAuth(() => removeStation(station.id, station.name))}
						>
							{t('library.delete_station')}
						</Button>
					</div>
				{/if}
			</div>
		{/each}
	</div>
{/if}

<LoginSheet open={loginSheetOpen} onSuccess={onLoginSuccess} onClose={onLoginClose} />
