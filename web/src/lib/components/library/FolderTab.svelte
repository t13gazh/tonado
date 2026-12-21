<script lang="ts">
	import { askConfirm } from '$lib/stores/confirm.svelte';
	import { t } from '$lib/i18n';
	import SortSelect from '$lib/components/ui/SortSelect.svelte';
	import EmptyState from '$lib/components/ui/EmptyState.svelte';
	import Button from '$lib/components/ui/Button.svelte';
	import TextField from '$lib/components/ui/TextField.svelte';
	import InlineError from '$lib/components/InlineError.svelte';
	import { library, player, ApiError, type MediaFolder, type MediaTrack } from '$lib/api';
	import { formatDuration, parseTrackName } from '$lib/utils';
	import { getPlayerState } from '$lib/stores/player.svelte';
	import { isStorageCritical } from '$lib/stores/health.svelte';
	import { canManageLibrary, isParentPinSet } from '$lib/stores/auth.svelte';
	import { addToast } from '$lib/stores/toast.svelte';
	import LoginSheet from '$lib/components/LoginSheet.svelte';
	import CoverArt from '$lib/components/CoverArt.svelte';
	import Icon from '$lib/components/Icon.svelte';
	import Spinner from '$lib/components/Spinner.svelte';
	import { librarySearch, normalizeForSearch } from '$lib/stores/librarySearch.svelte';
	import { goto } from '$app/navigation';
	import { tick } from 'svelte';
	import type { Snippet } from 'svelte';

	// Re-alias the shared normalize helper so the existing matchReason /
	// trackCache logic below stays untouched. Every library tab now derives
	// its filter from the same normalization rules (see librarySearch store).
	const normalize = normalizeForSearch;

	interface Props {
		folders: MediaFolder[];
		onError: (msg: string) => void;
		onReloadFolders: () => Promise<void>;
		playCircle: Snippet<[onclick: () => void, disabled?: boolean, nowActive?: boolean]>;
		chevron: Snippet<[expanded: boolean, onclick: () => void]>;
	}

	// `thumbnail` snippet was retired: folders now render CoverArt directly so the
	// on-disk / embedded cover served by `GET /api/library/cover` can flow through
	// the same load/fallback pipeline as radio/podcast/playlist rows.
	let { folders, onError, onReloadFolders, playCircle, chevron }: Props = $props();

	// Sort mode (persisted in localStorage). Default: alphabetical — matches prior behaviour.
	type SortMode = 'alpha' | 'recent' | 'duration';
	const SORT_STORAGE_KEY = 'tonado.library.folder_sort';
	const VALID_SORT_MODES: SortMode[] = ['alpha', 'recent', 'duration'];

	function loadSortMode(): SortMode {
		if (typeof localStorage === 'undefined') return 'alpha';
		const stored = localStorage.getItem(SORT_STORAGE_KEY);
		return VALID_SORT_MODES.includes(stored as SortMode) ? (stored as SortMode) : 'alpha';
	}

	let sortMode = $state<SortMode>(loadSortMode());

	function setSortMode(mode: SortMode): void {
		sortMode = mode;
		if (typeof localStorage !== 'undefined') {
			localStorage.setItem(SORT_STORAGE_KEY, mode);
		}
	}


	// Free-text search — owned by the page-level sticky SearchBar and shared
	// across every library tab via `librarySearch`. Not persisted — resets on
	// navigation. Debouncing happens in SearchBar (200 ms).
	const searchQuery = $derived(librarySearch.query);
	const normalizedQuery = $derived(normalize(searchQuery.trim()));
	const isSearching = $derived(normalizedQuery.length > 0);

	// Lazy track cache per folder path for cross-folder track-name search.
	// Only populated while searching; cleared when query becomes empty again.
	let trackCache = $state<Record<string, MediaTrack[]>>({});
	let tracksLoaded = $state(false);

	// Track-content search is expensive: fanning out `library.tracks()` over 200
	// folders on a Pi Zero W costs ~4 s and several MB of RAM. We therefore wait
	// until the query is meaningful (>=3 chars) before triggering the bulk
	// fetch. Folder-name matches are derived synchronously from the already
	// loaded `folders` prop, so they stay instant for 1–2 char queries.
	const TRACK_SEARCH_MIN_CHARS = 3;

	$effect(() => {
		if (isSearching && normalizedQuery.length >= TRACK_SEARCH_MIN_CHARS && !tracksLoaded) {
			tracksLoaded = true;
			void loadAllTracks();
		}
		if (!isSearching) {
			// Free memory once the search is closed; next search reloads fresh.
			trackCache = {};
			tracksLoaded = false;
		}
	});

	// Bounded-concurrency helper — keeps the lazy track fetch from spawning one
	// request per folder in parallel. On a Pi Zero W with 200 folders that would
	// mean 200 open HTTP connections + 200 MPD lookups on the first keystroke,
	// which risks OOM and starves the event loop. A worker pool of 4 keeps the
	// total memory footprint bounded while staying fast enough for perceived
	// responsiveness (~50 folders/sec on a Pi 3B+).
	async function withConcurrency<T, R>(
		items: T[],
		limit: number,
		fn: (item: T) => Promise<R>,
	): Promise<(R | undefined)[]> {
		const results: (R | undefined)[] = new Array(items.length);
		let i = 0;
		const workers = Array.from({ length: Math.min(limit, items.length) }, async () => {
			while (true) {
				const idx = i++;
				if (idx >= items.length) break;
				try {
					results[idx] = await fn(items[idx]);
				} catch {
					results[idx] = undefined;
				}
			}
		});
		await Promise.all(workers);
		return results;
	}

	async function loadAllTracks() {
		const targets = folders.map((f) => f.path);
		const results = await withConcurrency(targets, 4, (p) => library.tracks(p));
		const next: Record<string, MediaTrack[]> = {};
		results.forEach((value, i) => {
			if (value !== undefined) next[targets[i]] = value;
		});
		trackCache = next;
	}

	// Classifies why a folder matches the query. `null` = no match. `'name'` =
	// the folder name itself matches (no hint needed — user sees it already).
	// `track` = name didn't match, but a track inside did — we surface the first
	// matching track as a hint so it's obvious why the folder was kept.
	function matchReason(
		folder: MediaFolder,
		q: string,
	): { kind: 'name' } | { kind: 'track'; title: string } | null {
		if (!q) return { kind: 'name' };
		if (normalize(folder.name).includes(q)) return { kind: 'name' };
		const tracks = trackCache[folder.path];
		if (!tracks) return null;
		const hit = tracks.find((tr) => normalize(parseTrackName(tr.filename).title).includes(q));
		if (!hit) return null;
		return { kind: 'track', title: parseTrackName(hit.filename).title };
	}

	// Derived view: filter first (if searching), then sort. Does not mutate the prop.
	const sortedFolders = $derived.by(() => {
		const searched = isSearching
			? folders.filter((f) => matchReason(f, normalizedQuery) !== null)
			: folders;
		const arr = [...searched];
		if (sortMode === 'recent') {
			// Newest first: highest mtime at the top. Undefined/0 falls to the end.
			arr.sort((a, b) => (b.mtime ?? 0) - (a.mtime ?? 0));
		} else if (sortMode === 'duration') {
			// Longest first — what the user likely cares about when scanning by time.
			arr.sort((a, b) => (b.duration_seconds ?? 0) - (a.duration_seconds ?? 0));
		} else {
			// Alphabetical, locale-aware, case-insensitive.
			arr.sort((a, b) => a.name.localeCompare(b.name, undefined, { sensitivity: 'base' }));
		}
		return arr;
	});

	const playerState = $derived(getPlayerState());
	const nowPlayingUri = $derived(playerState.current_uri);
	const isPlaying = $derived(playerState.state === 'playing');

	let showNewFolder = $state(false);
	let newFolderName = $state('');
	let newFolderError = $state('');
	let expandedFolder = $state<string | null>(null);
	let folderTracks = $state<MediaTrack[]>([]);
	let uploadFolder = $state('');
	let uploadProgress = $state(0);
	let uploading = $state(false);
	let uploadCurrent = $state(0);
	let uploadTotal = $state(0);
	// Progress over the whole selection, not over the current file: with ten
	// files picked, a bar that ran to 100 % ten times told nobody how far along
	// the upload actually was.
	const uploadPercent = $derived(
		uploadTotal === 0
			? 0
			: Math.min(100, Math.round((((uploadCurrent - 1) + uploadProgress / 100) / uploadTotal) * 100)),
	);
	let fileInputs = $state<Record<string, HTMLInputElement | null>>({});

	// Rename state — mirrors the inline-edit pattern from PlaylistTab.
	let renamingPath = $state<string | null>(null);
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

	function isNowPlaying(type: 'folder' | 'url', path: string): boolean {
		if (type === 'folder') return nowPlayingUri.startsWith(path);
		return nowPlayingUri === path;
	}

	async function playContent(path: string) {
		try {
			if (isNowPlaying('folder', path)) {
				await player.toggle();
				return;
			}
			await player.playFolder(path);
			goto('/');
		} catch { onError(t('error.play_failed')); }
	}

	async function playFolderFromTrack(folderPath: string, startIndex: number) {
		try {
			await player.playFolder(folderPath, startIndex);
			goto('/');
		} catch { onError(t('error.play_failed')); }
	}

	// Blocking form errors sit at the field they belong to, not in the page's
	// notice band: the band scrolls away and says nothing about which field.
	async function createFolder() {
		newFolderError = '';
		if (!newFolderName.trim()) { newFolderError = t('library.folder_name_required'); return; }
		try {
			await library.createFolder(newFolderName.trim());
			newFolderName = '';
			showNewFolder = false;
			await onReloadFolders();
		} catch (err) {
			if (err instanceof ApiError && err.status === 409) newFolderError = t('library.folder_name_duplicate');
			else if (err instanceof ApiError && err.status === 400) newFolderError = t('library.folder_name_invalid');
			else newFolderError = t('error.create_failed');
		}
	}

	async function deleteFolder(name: string) {
		const ok = await askConfirm({
			title: t('library.confirm_delete_folder_title', { name }),
			body: t('library.confirm_delete_folder_body'),
			confirmLabel: t('general.delete'),
			cancelLabel: t('general.cancel'),
			destructive: true,
		});
		if (!ok) return;
		try {
			await library.deleteFolder(name);
			if (expandedFolder === name) expandedFolder = null;
			await onReloadFolders();
		} catch { onError(t('error.delete_failed')); }
	}

	async function startRename(folder: MediaFolder) {
		renamingPath = folder.path;
		renameValue = folder.name;
		renameError = '';
		await tick();
		renameInput?.focus();
		renameInput?.select();
	}

	function cancelRename() {
		renamingPath = null;
		renameValue = '';
		renameError = '';
	}

	async function submitRename(folder: MediaFolder) {
		const trimmed = renameValue.trim();
		renameError = '';
		if (!trimmed) { renameError = t('library.folder_name_required'); return; }
		if (trimmed === folder.name) { cancelRename(); return; }
		// Duplicate check (client-side; backend enforces too). Folder `path`
		// equals the folder name, so we compare against it case-insensitively.
		const duplicate = folders.some(
			(f) => f.path !== folder.path && f.name.trim().toLowerCase() === trimmed.toLowerCase(),
		);
		if (duplicate) { renameError = t('library.folder_name_duplicate'); return; }
		// Simple client-side invalid-char guard — same character class the
		// backend rejects. Backend remains source of truth.
		if (/[\\/:\x00-\x1f\x7f<>:"|?*]/.test(trimmed)) {
			renameError = t('library.folder_name_invalid');
			return;
		}
		const oldPath = folder.path;
		try {
			await library.renameFolder(oldPath, trimmed);
			renamingPath = null;
			renameValue = '';
			if (expandedFolder === oldPath) expandedFolder = trimmed;
			await onReloadFolders();
			addToast(t('library.folder_renamed'), 'success');
		} catch (err) {
			if (err instanceof ApiError) {
				if (err.status === 409) renameError = t('library.folder_name_duplicate');
				else if (err.status === 400) renameError = t('library.folder_name_invalid');
				else renameError = t('error.save_failed');
			} else {
				renameError = t('error.save_failed');
			}
		}
	}

	function onRenameKeydown(e: KeyboardEvent, folder: MediaFolder) {
		if (e.key === 'Enter') { e.preventDefault(); requireAuth(() => submitRename(folder)); }
		else if (e.key === 'Escape') { e.preventDefault(); cancelRename(); }
	}

	async function toggleFolder(name: string) {
		if (expandedFolder === name) {
			expandedFolder = null;
			folderTracks = [];
		} else {
			expandedFolder = name;
			try { folderTracks = await library.tracks(name); }
			catch { onError(t('error.load_failed')); }
		}
	}

	/**
	 * Uploads a whole selection and keeps going when one file fails.
	 *
	 * It used to abort the loop on the first error and say "upload failed" --
	 * with ten files picked, nobody could tell whether two or nine had made it,
	 * and the only way to find out was to open the folder and count. Now every
	 * file gets its turn and the message names the ones that did not work.
	 *
	 * Two exceptions end the run at once, because every remaining file would
	 * fail for the same reason and ten identical refusals are not a report:
	 *  - a refused login (403),
	 *  - the box's upload limit (429). It takes five uploads per minute, so
	 *    picking a ten-track album runs into it from the sixth file. Listing
	 *    those five as "did not work" would blame the files; the message says
	 *    what arrived and that the rest works in a minute.
	 */
	async function handleFiles(folderName: string, files: File[]) {
		if (isStorageCritical()) { onError(t('health.storage_critical')); return; }
		uploadFolder = folderName; uploading = true;
		uploadTotal = files.length; uploadCurrent = 0;
		const failed: string[] = [];
		const zuGross: string[] = [];
		let abbruch = '';
		let listeNeuLaden = false;
		try {
			for (let i = 0; i < files.length; i++) {
				uploadCurrent = i + 1; uploadProgress = 0;
				const file = files[i];
				try {
					// Image drops should land as folder cover, not as a track file.
					// Without this branch the file ends up as `IMG_1234.jpg` in the
					// folder and the scanner never surfaces it as cover art (embedded
					// ID3 art would win). The cover endpoint renames to `cover.{ext}`
					// so on-disk art beats ID3 as documented in the library service.
					if (file.type.startsWith('image/')) {
						await library.uploadCover(folderName, file);
						uploadProgress = 100;
					} else {
						await library.upload(folderName, file, (pct) => { uploadProgress = pct; });
					}
				} catch (err) {
					if (err instanceof ApiError && err.status === 403) {
						abbruch = t('error.upload_auth_required');
						break;
					}
					if (err instanceof ApiError && err.status === 429) {
						abbruch = t('library.upload_rate_limited');
						break;
					}
					if (err instanceof ApiError && err.status === 413) zuGross.push(file.name);
					else failed.push(file.name);
				}
			}
			listeNeuLaden = true;
			try {
				await onReloadFolders();
				if (expandedFolder === folderName) folderTracks = await library.tracks(folderName);
				listeNeuLaden = false;
			} catch { /* reported below -- the upload report comes first */ }
		} finally {
			uploading = false; uploadFolder = '';
		}

		// Der Bericht nennt immer, wie viele angekommen sind -- auch bei einem
		// Abbruch. "Anmeldung abgelaufen" allein verschweigt die vier Dateien,
		// die vorher durchgingen.
		const gescheitert = failed.length + zuGross.length;
		const angekommen = uploadCurrent - gescheitert - (abbruch ? 1 : 0);
		const teile: string[] = [];
		if (abbruch) {
			teile.push(abbruch);
			if (angekommen > 0) teile.push(t('library.upload_arrived', { ok: angekommen, total: files.length }));
		} else if (gescheitert > 0) {
			if (gescheitert === files.length) {
				teile.push(zuGross.length === files.length ? t('error.upload_too_large') : t('error.upload_failed'));
			} else {
				teile.push(t('library.upload_partial', {
					ok: files.length - gescheitert,
					total: files.length,
					files: [...failed, ...zuGross].join(', '),
				}));
			}
			// Zu grosse Dateien beim Namen nennen: "Datei ist zu gross" ohne
			// Bezug half bei zehn Dateien niemandem.
			if (zuGross.length > 0 && gescheitert !== files.length) {
				teile.push(t('library.upload_too_large_files', { files: zuGross.join(', ') }));
			}
		}
		if (listeNeuLaden) teile.push(t('error.load_failed'));
		if (teile.length > 0) onError(teile.join(' '));
	}
</script>

<!--
	Search is rendered as a sticky bar on the library page (`+page.svelte`) so
	it stays visible across all tabs and uses the shared `librarySearch` store.
-->

<div class="flex items-center justify-between gap-2 mb-3">
	{#if showNewFolder}
		<Button variant="ghost" onclick={() => { showNewFolder = false; newFolderError = ''; }}>{t('content.close_form')}</Button>
	{:else}
		<Button variant="link" onclick={() => requireAuth(() => { showNewFolder = true; })}>+ {t('content.new_folder')}</Button>
	{/if}
	<SortSelect
		label={t('library.sort_label')}
		value={sortMode}
		onChange={setSortMode}
		options={[{ id: 'alpha', label: t('library.sort_alpha') }, { id: 'recent', label: t('library.sort_recent') }, { id: 'duration', label: t('library.sort_duration') }]}
	/>
</div>
{#if showNewFolder}
	<div class="mb-4 p-3 bg-surface-light rounded-xl">
		<TextField
			id="new-folder-name"
			label={t('content.folder_name')}
			bind:value={newFolderName}
			error={newFolderError || null}
			onkeydown={(e: KeyboardEvent) => e.key === 'Enter' && requireAuth(createFolder)}
		>
			{#snippet action()}
				<Button onclick={() => requireAuth(createFolder)}>{t('general.save')}</Button>
			{/snippet}
		</TextField>
	</div>
{/if}
{#if folders.length === 0}
	<EmptyState title={t('library.empty')} body={t('library.empty_hint')} />
{:else if sortedFolders.length === 0}
	<EmptyState title={t('library.search_no_results', { query: searchQuery })} />
{:else}
	<div class="flex flex-col gap-2">
		{#each sortedFolders as folder (folder.path)}
			{@const expanded = expandedFolder === folder.path}
			{@const reason = isSearching ? matchReason(folder, normalizedQuery) : null}
			<div class="bg-surface-light rounded-xl overflow-hidden">
				<div class="flex items-center gap-2 p-3 transition-colors hover:bg-surface-lighter/40">
					{@render playCircle(() => playContent(folder.path), folder.track_count === 0, isNowPlaying('folder', folder.path))}
					<!--
					  Folder cover: resolved by `GET /api/library/cover?path=…&kind=folder`,
					  which prefers an on-disk `cover.*` file and falls back to the first
					  embedded APIC/Picture tag. CoverArt handles 404/error via the
					  gradient + initial tile so folders without any art still render.
					-->
					<div class="w-10 h-10 flex-shrink-0">
						<CoverArt src={library.coverUrl(folder.path, 'folder')} title={folder.name} size="sm" />
					</div>
					<!-- A clickable row, not a button: see the note in Button.svelte. -->
					<button onclick={() => toggleFolder(folder.path)} class="flex-1 min-w-0 text-left">
						<p class="text-sm font-medium text-text truncate">{folder.name}</p>
						<p class="text-xs text-text-muted">{t('content.tracks', { count: folder.track_count })}{folder.duration_seconds ? ` · ${formatDuration(folder.duration_seconds)}` : ''}</p>
						{#if reason && reason.kind === 'track'}
							<!-- Track-match surfaces why this folder is in the search result set. -->
							<p class="text-xs text-primary/80 truncate mt-0.5">{t('library.search_match_track', { track: reason.title })}</p>
						{/if}
					</button>
					{@render chevron(expanded, () => toggleFolder(folder.path))}
				</div>
				{#if expanded}
					{@const isRenaming = renamingPath === folder.path}
					<div class="px-3 pb-3 border-t border-surface-lighter">
							<div class="py-2">
								{#if isRenaming}
									<div class="flex flex-col gap-2 p-2 bg-surface rounded-lg">
										<!-- Feste Kennung statt Ordnerpfad: ein Pfad mit Leerzeichen
										     ("Meine Musik") ergibt in aria-describedby zwei Kennungen,
										     die es beide nicht gibt -- die Meldung wird dann nie
										     vorgelesen. Es ist immer nur eine Zeile im Umbenennen. -->
										<label class="text-2xs text-text-muted uppercase tracking-wider" for="folder-rename">{t('library.folder_rename')}</label>
										<input
											id="folder-rename"
											bind:this={renameInput}
											bind:value={renameValue}
											onkeydown={(e) => onRenameKeydown(e, folder)}
											type="text"
											maxlength="200"
											placeholder={t('content.folder_name')}
											aria-invalid={renameError ? 'true' : undefined}
											aria-describedby={renameError ? "folder-rename-error" : undefined}
											class="min-h-11 px-3 py-2 bg-surface-light border rounded-lg text-text text-sm focus:outline-none focus:border-primary {renameError ? 'border-red-500/60' : 'border-surface-lighter'}"
										/>
										<InlineError message={renameError} id="folder-rename-error" />
										<div class="flex gap-2 justify-end">
											<Button variant="ghost" onclick={cancelRename}>{t('general.cancel')}</Button>
											<Button
												onclick={() => requireAuth(() => submitRename(folder))}
												disabled={!renameValue.trim()}
											>
												{t('general.save')}
											</Button>
										</div>
									</div>
								{:else}
									<Button variant="ghost" size="sm" onclick={() => requireAuth(() => startRename(folder))}>
										<Icon name="edit" size={14} />
										{t('library.folder_rename')}
									</Button>
								{/if}
							</div>
							<div class="flex items-center gap-2 py-2">
								<Button variant="secondary" size="sm" onclick={() => requireAuth(() => { fileInputs[folder.path]?.click(); })}>
									<svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4M17 8l-5-5-5 5M12 3v12"/></svg>
									{t('library.upload')}
								</Button>
								<input bind:this={fileInputs[folder.path]} type="file" multiple accept="audio/*,image/*" class="hidden" onchange={(e) => {
										const el = e.target as HTMLInputElement;
										// Erst kopieren, dann leeren: el.value = '' leert auch
										// el.files. Geleert wird es, damit dieselbe Auswahl nach
										// einem Fehlschlag erneut ein change-Ereignis ausloest --
										// sonst passiert beim zweiten Versuch gar nichts.
										const dateien = Array.from(el.files ?? []);
										el.value = '';
										if (dateien.length) handleFiles(folder.path, dateien);
									}} />
							</div>
						{#if uploading && uploadFolder === folder.path}
							<div class="flex items-center justify-between mb-1">
								{#if uploadTotal > 1}
									<p class="text-xs text-text-muted">{t('library.upload_progress', { current: uploadCurrent, total: uploadTotal })}</p>
								{:else}
									<p class="text-xs text-text-muted">{t('library.upload')}</p>
								{/if}
								<!-- tabular-nums: the number counts upwards and must not
								     shift the line sideways while it does. -->
								<p class="text-xs text-text-muted tabular-nums">{uploadPercent} %</p>
							</div>
							<!-- A real progressbar, not a coloured div: the number is
							     measured (bytes sent), so the screen reader gets it too. -->
							<div
								class="mb-2 h-1.5 bg-surface-lighter rounded-full overflow-hidden"
								role="progressbar"
								aria-label={t('library.upload')}
								aria-valuemin="0"
								aria-valuemax="100"
								aria-valuenow={uploadPercent}
							>
								<div class="h-full bg-primary transition-[width] duration-200" style="width: {uploadPercent}%"></div>
							</div>
						{/if}
						{#if folderTracks.length > 0}
							<div class="flex flex-col">
								{#each folderTracks as track, i}
									<!-- Track rows are rows, not buttons. -->
									<button
										onclick={() => playFolderFromTrack(folder.path, i)}
										class="flex items-center gap-2 py-2 min-h-11 text-xs w-full text-left hover:bg-surface-lighter/50 rounded transition-colors {i > 0 ? 'border-t border-surface-lighter/50' : ''}"
									>
										<span class="w-5 flex-shrink-0 flex items-center justify-center">
											{#if isNowPlaying('folder', track.path) && isPlaying}
												<svg class="w-3.5 h-3.5 text-primary" viewBox="0 0 24 24" fill="currentColor"><rect x="6" y="4" width="4" height="16"/><rect x="14" y="4" width="4" height="16"/></svg>
											{:else}
												<svg class="w-3.5 h-3.5 text-text-muted" viewBox="0 0 24 24" fill="currentColor"><path d="M8 5v14l11-7z"/></svg>
											{/if}
										</span>
										<span class="flex-1 truncate {isNowPlaying('folder', track.path) ? 'text-primary font-medium' : 'text-text'}">{parseTrackName(track.filename).title}</span>
										<span class="text-text-muted tabular-nums shrink-0">{formatDuration(track.duration_seconds)}</span>
									</button>
								{/each}
							</div>
						{:else}
							<p class="text-xs text-text-muted py-2">{t('library.no_tracks')}</p>
						{/if}
						<div class="mt-2 pt-2 border-t border-surface-lighter">
								<Button variant="ghost-danger" size="sm" onclick={() => requireAuth(() => deleteFolder(folder.path))}>{t('library.delete_folder')}</Button>
							</div>
					</div>
				{/if}
			</div>
		{/each}
	</div>
{/if}

<LoginSheet open={loginSheetOpen} onSuccess={onLoginSuccess} onClose={onLoginClose} />
