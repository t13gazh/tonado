/**
 * Global toast notification store for Svelte 5.
 * Supports success, error, and info toasts with auto-dismiss.
 *
 * Usage:
 *   import { addToast, getToasts } from '$lib/stores/toast.svelte';
 *   addToast('Gespeichert', 'success');
 *
 * The countdown stops while the tab is hidden and while a pointer rests on a
 * toast. A blind timer meant the message could be gone before anyone saw it --
 * glance away for the seconds a parent needs to look at the child, and the
 * only confirmation of what just happened has expired.
 */

export type ToastType = 'success' | 'error' | 'info';

export interface Toast {
	id: number;
	message: string;
	type: ToastType;
}

const DURATION_MS: Record<ToastType, number> = {
	success: 4000,
	error: 5000,
	info: 4000,
};

const MAX_TOASTS = 3;

let nextId = 0;
let toasts = $state<Toast[]>([]);

/** What is left to run for a toast, and when the current run started. */
interface Countdown {
	timer: ReturnType<typeof setTimeout> | null;
	remaining: number;
	startedAt: number;
}

const countdowns = new Map<number, Countdown>();
let paused = false;
let hoveredId: number | null = null;

function run(id: number): void {
	const c = countdowns.get(id);
	if (!c || c.timer) return;
	c.startedAt = Date.now();
	c.timer = setTimeout(() => {
		countdowns.delete(id);
		toasts = toasts.filter((t) => t.id !== id);
	}, c.remaining);
}

function hold(id: number): void {
	const c = countdowns.get(id);
	if (!c?.timer) return;
	clearTimeout(c.timer);
	c.timer = null;
	c.remaining = Math.max(500, c.remaining - (Date.now() - c.startedAt));
}

/** Add a toast notification. Auto-dismisses after type-specific duration. Deduplicates identical messages. */
export function addToast(message: string, type: ToastType = 'success'): void {
	// Deduplicate: skip if same message already shown
	if (toasts.some((t) => t.message === message && t.type === type)) return;

	const id = nextId++;
	toasts = [...toasts, { id, message, type }];

	// Enforce max limit — remove oldest
	if (toasts.length > MAX_TOASTS) {
		const oldest = toasts[0];
		removeToast(oldest.id);
	}

	countdowns.set(id, { timer: null, remaining: DURATION_MS[type], startedAt: 0 });
	if (!paused) run(id);
}

/** Remove a toast by id. */
export function removeToast(id: number): void {
	hold(id);
	countdowns.delete(id);
	toasts = toasts.filter((t) => t.id !== id);
}

/** Pointer resting on a toast: stop its countdown until it leaves. */
export function pauseToast(id: number): void {
	hoveredId = id;
	hold(id);
}

/** Pointer left: resume, unless the tab itself is hidden. */
export function resumeToast(id: number): void {
	if (hoveredId === id) hoveredId = null;
	if (!paused) run(id);
}

function pauseAll(): void {
	paused = true;
	for (const id of countdowns.keys()) hold(id);
}

function resumeAll(): void {
	paused = false;
	for (const id of countdowns.keys()) {
		if (id !== hoveredId) run(id);
	}
}

if (typeof document !== 'undefined') {
	document.addEventListener('visibilitychange', () => {
		if (document.hidden) pauseAll();
		else resumeAll();
	});
}

/** Get current toasts (reactive). */
export function getToasts(): Toast[] {
	return toasts;
}
