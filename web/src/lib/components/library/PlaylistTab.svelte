<script lang="ts">
	import { askConfirm } from '$lib/stores/confirm.svelte';
	import { t } from '$lib/i18n';
	import Button from '$lib/components/ui/Button.svelte';
	import TextField from '$lib/components/ui/TextField.svelte';
	import InlineError from '$lib/components/InlineError.svelte';
	import SortSelect from '$lib/components/ui/SortSelect.svelte';
	import EmptyState from '$lib/components/ui/EmptyState.svelte';
	import { library, playlistsApi, ApiError, type MediaFolder, type PlaylistSummary, type PlaylistDetail } from '$lib/api';
	import { formatDuration, parseTrackName } from '$lib/utils';
	import { canManageLibrary, isParentPinSet } from '$lib/stores/auth.svelte';
	import { addToast } from '$lib/stores/toast.svelte';
	import LoginSheet from '$lib/components/LoginSheet.svelte';
	import CoverArt from '$lib/components/CoverArt.svelte';
	import Icon from '$lib/components/Icon.svelte';
	import { librarySearch, normalizeForSearch } from '$lib/stores/librarySearch.svelte';
	import { goto } from '$app/navigation';
	import { tick } from 'svelte';
	import type { Snippet } from 'svelte';

	interface Props {
		allPlaylists: PlaylistSummary[];
		folders: MediaFolder[];
		onError: (msg: string) => void;
		onReloadPlaylists: () => Promise<void>;
		playCircle: Snippet<[onclick: () => void, disabled?: boolean, nowActive?: boolean]>;
		chevron: Snippet<[expanded: boolean, onclick: () => void]>;
	}

	// Thumbnail snippet was dropped when CoverArt replaced the generic icon
	// placeholders (commit de38552). Only FolderTab still renders a thumbnail.
	let { allPlaylists, folders, onError, onReloadPlaylists, playCircle, chevron }: Props = $props();

	// Sort mode (persisted in localStorage). Default: alphabetical.
	type SortMode = 'alpha' | 'recent' | 'duration';
	const SORT_STORAGE_KEY = 'tonado.library.playlist_sort';
	const VALID_SORT_MODES: readonly SortMode[] = ['alpha', 'recent', 'duration'] as const;

	function loadSortMode(): SortMode {
		if (typeof localStorage === 'undefined') return 'alpha';
		const stored = localStorage.getItem(SORT_STORAGE_KEY);
		return VALID_SORT_MODES.includes(stored as SortMode) ? (stored as SortMode) : 'alpha';
	}

	let sortMode = $state<SortMode>(loadSortMode());
	let radioRefs = $state<Record<SortMode, HTMLButtonElement | null>>({
		alpha: null,
		recent: null,
		duration: null,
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

	// Derived filtered + sorted view — does not mutate the prop.
	// Filter: playlist name only. Playlist items (entries) are fetched lazily on
	// expand, so they stay outside the cheap client-side filter.
	// Recent: created_at DESC (newest first); falls back to id DESC when timestamp missing.
	// Duration: longest first — empty playlists sink to the bottom.
	const sortedPlaylists = $derived.by(() => {
		const searched = isSearching
			? allPlaylists.filter((p) => normalizeForSearch(p.name).includes(normalizedQuery))
			: allPlaylists;
		const arr = [...searched];
		if (sortMode === 'recent') {
			arr.sort((a, b) => {
				const av = a.created_at ?? '';
				const bv = b.created_at ?? '';
				if (av === bv) return b.id - a.id;
				return bv.localeCompare(av);
			});
		} else if (sortMode === 'duration') {
			arr.sort((a, b) => (b.duration_seconds ?? 0) - (a.duration_seconds ?? 0));
		} else {
			arr.sort((a, b) => a.name.localeCompare(b.name, undefined, { sensitivity: 'base' }));
		}
		return arr;
	});

	let showNewPlaylist = $state(false);
	let newPlaylistName = $state('');
	let newPlaylistError = $state('');
	let expandedPlaylist = $state<PlaylistDetail | null>(null);
	let showAddItem = $state(false);
	let newItemPath = $state('');
	let newItemTitle = $state('');

	// Rename state
	let renamingId = $state<number | null>(null);
	let renameValue = $state('');
	let renameError = $state('');
	let renameInput = $state<HTMLInputElement | null>(null);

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

	// Blocking form errors sit at the field they belong to, not in the page's
	// notice band: the band scrolls away and says nothing about which field.
	async function createPlaylist() {
		const trimmed = newPlaylistName.trim();
		newPlaylistError = '';
		if (!trimmed) { newPlaylistError = t('library.playlist_name_required'); return; }
		if (allPlaylists.some((p) => p.name.trim().toLowerCase() === trimmed.toLowerCase())) {
			newPlaylistError = t('library.playlist_name_duplicate');
			return;
		}
		try {
			await playlistsApi.create(trimmed);
			newPlaylistName = ''; showNewPlaylist = false;
			await onReloadPlaylists();
		} catch (err) {
			// 409 kommt von der Box, wenn die Liste hier veraltet ist (zweites
			// Handy hat den Namen gerade vergeben). "Anlegen fehlgeschlagen"
			// verschweigt genau den einen Grund, den man beheben kann.
			newPlaylistError =
				err instanceof ApiError && err.status === 409
					? t('library.playlist_name_duplicate')
					: t('error.create_failed');
		}
	}

	async function removePlaylist(id: number, name: string) {
		const ok = await askConfirm({
			title: t('library.confirm_delete_playlist_title', { name }),
			body: t('library.confirm_delete_playlist_body'),
			confirmLabel: t('general.delete'),
			cancelLabel: t('general.cancel'),
			destructive: true,
		});
		if (!ok) return;
		try {
			await playlistsApi.delete(id);
			if (expandedPlaylist?.id === id) expandedPlaylist = null;
			await onReloadPlaylists();
		} catch { onError(t('error.delete_failed')); }
	}

	async function startRename(pl: PlaylistSummary) {
		renamingId = pl.id;
		renameValue = pl.name;
		renameError = '';
		await tick();
		renameInput?.focus();
		renameInput?.select();
	}

	function cancelRename() {
		renamingId = null;
		renameValue = '';
		renameError = '';
	}

	async function submitRename(pl: PlaylistSummary) {
		const trimmed = renameValue.trim();
		renameError = '';
		if (!trimmed) { renameError = t('library.playlist_name_required'); return; }
		if (trimmed === pl.name) { cancelRename(); return; }
		// Duplicate check (client side; backend enforces too)
		if (allPlaylists.some(p => p.id !== pl.id && p.name.trim().toLowerCase() === trimmed.toLowerCase())) {
			renameError = t('library.playlist_name_duplicate');
			return;
		}
		const id = pl.id;
		try {
			await playlistsApi.rename(id, trimmed);
			renamingId = null;
			renameValue = '';
			if (expandedPlaylist?.id === id) {
				expandedPlaylist = { ...expandedPlaylist, name: trimmed };
			}
			await onReloadPlaylists();
			addToast(t('library.playlist_renamed'), 'success');
		} catch {
			renameError = t('error.save_failed');
		}
	}

	function onRenameKeydown(e: KeyboardEvent, pl: PlaylistSummary) {
		if (e.key === 'Enter') { e.preventDefault(); requireAuth(() => submitRename(pl)); }
		else if (e.key === 'Escape') { e.preventDefault(); cancelRename(); }
	}

	async function togglePlaylist(id: number) {
		if (expandedPlaylist?.id === id) { expandedPlaylist = null; }
		else { try { expandedPlaylist = await playlistsApi.get(id); } catch { onError(t('error.load_failed')); } }
	}

	async function addPlaylistItem() {
		if (!expandedPlaylist || !newItemPath.trim()) return;
		try {
			await playlistsApi.addItem(expandedPlaylist.id, 'folder', newItemPath.trim(), newItemTitle.trim() || undefined);
			newItemPath = ''; newItemTitle = ''; showAddItem = false;
			expandedPlaylist = await playlistsApi.get(expandedPlaylist.id);
			await onReloadPlaylists();
		} catch { onError(t('error.save_failed')); }
	}

	async function removePlaylistItem(itemId: number) {
		if (!expandedPlaylist) return;
		try {
			await playlistsApi.removeItem(itemId);
			expandedPlaylist = await playlistsApi.get(expandedPlaylist.id);
			await onReloadPlaylists();
		} catch { onError(t('error.delete_failed')); }
	}
</script>

<div class="flex items-center justify-between gap-2 mb-3">
	{#if showNewPlaylist}
		<Button variant="ghost" onclick={() => { showNewPlaylist = false; newPlaylistError = ''; }}>{t('content.close_form')}</Button>
	{:else}
		<Button variant="link" onclick={() => requireAuth(() => { showNewPlaylist = true; })}>
			+ {t('content.playlist_new')}
		</Button>
	{/if}
	<SortSelect
		label={t('library.sort_label')}
		value={sortMode}
		onChange={setSortMode}
		options={[{ id: 'alpha', label: t('library.sort_alpha') }, { id: 'recent', label: t('library.sort_recent') }, { id: 'duration', label: t('library.sort_duration') }]}
	/>
</div>
{#if showNewPlaylist}
	<div class="mb-4 p-3 bg-surface-light rounded-xl">
		<TextField
			id="new-playlist-name"
			label={t('content.playlist_name')}
			bind:value={newPlaylistName}
			error={newPlaylistError || null}
			onkeydown={(e: KeyboardEvent) => e.key === 'Enter' && requireAuth(createPlaylist)}
		>
			{#snippet action()}
				<Button onclick={() => requireAuth(createPlaylist)}>{t('general.save')}</Button>
			{/snippet}
		</TextField>
	</div>
{/if}
{#if allPlaylists.length === 0}
	<EmptyState title={t('content.playlist_empty')} body={t('content.playlist_empty_hint')} />
{:else if sortedPlaylists.length === 0}
	<!-- Search filtered out every playlist; distinct from "no playlists at all". -->
	<EmptyState title={t('library.search_no_results', { query: searchQuery })} />
{:else}
	<div class="flex flex-col gap-2">
		{#each sortedPlaylists as pl (pl.id)}
			{@const expanded = expandedPlaylist?.id === pl.id}
			{@const isRenaming = renamingId === pl.id}
			<div class="bg-surface-light rounded-xl overflow-hidden">
				<div class="flex items-center gap-2 p-3 transition-colors hover:bg-surface-lighter/40">
					{@render playCircle(async () => { await playlistsApi.play(pl.id); goto('/'); }, pl.item_count === 0)}
					<!--
					  Top-level playlist row: backend has no dedicated cover field on
					  PlaylistSummary — render gradient + initial fallback only.
					  (Backlog: PlaylistSummary.cover_track_path for first-item cover.)
					-->
					<div class="w-10 h-10 flex-shrink-0">
						<CoverArt title={pl.name} size="sm" />
					</div>
					<!-- A clickable row, not a button: see the note in Button.svelte. -->
					<button onclick={() => togglePlaylist(pl.id)} class="flex-1 min-w-0 text-left">
						<p class="text-sm font-medium text-text truncate">{pl.name}</p>
						<p class="text-xs text-text-muted">{t('library.entries', { count: pl.item_count })}{pl.duration_seconds ? ` · ${formatDuration(pl.duration_seconds)}` : ''}</p>
					</button>
					{@render chevron(expanded, () => togglePlaylist(pl.id))}
				</div>
				{#if expanded}
					<div class="px-3 pb-3 border-t border-surface-lighter">
						<div class="py-2">
							{#if isRenaming}
								<div class="flex flex-col gap-2 p-2 bg-surface rounded-lg">
									<label class="text-2xs text-text-muted uppercase tracking-wider" for="rename-input-{pl.id}">{t('library.playlist_rename')}</label>
									<input
										id="rename-input-{pl.id}"
										bind:this={renameInput}
										bind:value={renameValue}
										onkeydown={(e) => onRenameKeydown(e, pl)}
										type="text"
										maxlength="100"
										placeholder={t('content.playlist_name')}
										aria-invalid={renameError ? 'true' : undefined}
										aria-describedby={renameError ? `rename-error-${pl.id}` : undefined}
										class="min-h-11 px-3 py-2 bg-surface-light border rounded-lg text-text text-sm focus:outline-none focus:border-primary {renameError ? 'border-red-500/60' : 'border-surface-lighter'}"
									/>
									<InlineError message={renameError} id="rename-error-{pl.id}" />
									<div class="flex gap-2 justify-end">
										<Button variant="ghost" onclick={cancelRename}>{t('general.cancel')}</Button>
										<Button
											onclick={() => requireAuth(() => submitRename(pl))}
											disabled={!renameValue.trim()}
										>
											{t('general.save')}
										</Button>
									</div>
								</div>
							{:else}
								<Button variant="ghost" size="sm" onclick={() => requireAuth(() => startRename(pl))}>
									<Icon name="edit" size={14} />
									{t('library.playlist_rename')}
								</Button>
							{/if}
						</div>
						<div class="py-2">
							{#if showAddItem}
								<div class="flex flex-col gap-2 p-2 bg-surface rounded-lg">
									{#if folders.length > 0}
										<p class="text-2xs text-text-muted uppercase tracking-wider">{t('library.select_folder')}</p>
										<div class="flex flex-wrap gap-1">
											{#each folders as f}
												<!-- A pill with a selected state, which Button
											     deliberately does not cover (see its note). -->
											<button onclick={() => { newItemPath = f.path; newItemTitle = f.name; }}
													class="px-2 py-1 rounded text-xs transition-colors {newItemPath === f.path ? 'bg-primary text-white' : 'bg-surface-lighter text-text-muted hover:text-text'}"
												>{f.name}</button>
											{/each}
										</div>
									{/if}
									<TextField
										id="playlist-item-path-{pl.id}"
										label={t('library.manual_path')}
										bind:value={newItemPath}
									/>
									<TextField
										id="playlist-item-title-{pl.id}"
										label={t('library.display_name_placeholder')}
										bind:value={newItemTitle}
									/>
									<div class="flex gap-2 justify-end">
										<Button variant="ghost" size="sm" onclick={() => (showAddItem = false)}>
											{t('general.cancel')}
										</Button>
										<Button
											size="sm"
											onclick={() => requireAuth(addPlaylistItem)}
											disabled={!newItemPath.trim()}
										>
											{t('general.save')}
										</Button>
									</div>
								</div>
							{:else}
								<Button variant="link" size="sm" onclick={() => requireAuth(() => { showAddItem = true; })}>
									{t('library.add_entry')}
								</Button>
							{/if}
						</div>
						{#if expandedPlaylist && expandedPlaylist.items.length > 0}
							<div class="flex flex-col">
								<!--
								  coverSrc precedence:
								  1. folder → library cover endpoint (on-disk / embedded art)
								  2. stream/podcast → backend-resolved thumbnail_url (station logo
								     or podcast artwork). Playlist/command items and stream/podcast
								     entries without a matching catalog row fall through to the
								     CoverArt gradient fallback keyed on the (item.title) initial.
								-->
								{#each expandedPlaylist.items as item, i}
									{@const itemTitle = item.title || parseTrackName(item.content_path).title}
									{@const coverSrc = item.content_type === 'folder'
										? library.coverUrl(item.content_path, 'folder')
										: (item.content_type === 'stream' || item.content_type === 'podcast')
											? (item.thumbnail_url ?? undefined)
											: undefined}
									<!-- Kein py hier: der Loesch-Knopf in der Zeile bringt
									     schon 44 px mit, mit Innenabstand waere die Zeile 60 px
									     hoch und damit hoeher als jede andere Zeile. -->
									<div class="flex items-center gap-2 min-h-11 text-xs {i > 0 ? 'border-t border-surface-lighter/50' : ''}">
										<span class="w-5 text-text-muted text-right tabular-nums">{item.position}</span>
										<div class="w-8 h-8 flex-shrink-0">
											<CoverArt src={coverSrc} title={itemTitle} size="sm" />
										</div>
										<span class="flex-1 text-text truncate">{itemTitle}</span>
										{#if item.duration_seconds}<span class="text-text-muted tabular-nums shrink-0">{formatDuration(item.duration_seconds)}</span>{/if}
										<!-- Icon-only control inside a row: Button's padding
										     would make it narrower than the 44 px it has now. -->
										<button onclick={() => requireAuth(() => removePlaylistItem(item.id))} class="p-0.5 text-text-muted/40 hover:text-red-400 min-h-11 min-w-[44px] flex items-center justify-center">
											<Icon name="x" size={14} />
										</button>
									</div>
								{/each}
							</div>
						{:else}
							<p class="text-xs text-text-muted py-1">{t('library.no_entries')}</p>
						{/if}
						<div class="mt-2 pt-2 border-t border-surface-lighter">
							<Button
								variant="ghost-danger"
								size="sm"
								onclick={() => requireAuth(() => removePlaylist(pl.id, pl.name))}
							>
								{t('library.delete_playlist')}
							</Button>
						</div>
					</div>
				{/if}
			</div>
		{/each}
	</div>
{/if}

<LoginSheet open={loginSheetOpen} onSuccess={onLoginSuccess} onClose={onLoginClose} />
