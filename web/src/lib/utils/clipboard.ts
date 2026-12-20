/**
 * Copy a short string to the clipboard, on the box as well as on a laptop.
 *
 * `navigator.clipboard` only exists in a secure context -- HTTPS or
 * localhost. The box answers over plain HTTP on its own address, so on the
 * very device this matters on (a parent writing down the recovery WiFi
 * password) the modern API is simply not there, and the copy button in the
 * settings quietly reported a failure.
 *
 * The fallback is the old selection trick: a textarea off-screen, selected,
 * `document.execCommand('copy')`. Deprecated, still implemented everywhere,
 * and the only thing that works over HTTP.
 *
 * Returns whether the text actually reached the clipboard, so the caller can
 * say "copied" only when it is true -- a button that claims success while the
 * clipboard is empty is worse than one that says it did not work.
 */
export async function copyText(text: string): Promise<boolean> {
	if (!text) return false;
	try {
		if (typeof navigator !== 'undefined' && navigator.clipboard && window.isSecureContext) {
			await navigator.clipboard.writeText(text);
			return true;
		}
	} catch {
		// Permission refused or no clipboard -- fall through to the old way.
	}
	if (typeof document === 'undefined') return false;
	const field = document.createElement('textarea');
	field.value = text;
	// Off-screen rather than hidden: a display:none element cannot be selected.
	field.style.position = 'fixed';
	field.style.top = '-1000px';
	field.style.opacity = '0';
	// iOS ignores select() on a readonly field and refuses to select a plain
	// textarea at all; it wants an editable element and an explicit range.
	// Everywhere else readonly is the better choice, because it keeps the
	// on-screen keyboard from flashing up.
	const iOS = /iPad|iPhone|iPod/.test(navigator.userAgent ?? '');
	if (iOS) {
		field.contentEditable = 'true';
		field.readOnly = false;
	} else {
		field.setAttribute('readonly', '');
	}
	document.body.appendChild(field);
	try {
		if (iOS) {
			const range = document.createRange();
			range.selectNodeContents(field);
			const selection = window.getSelection();
			selection?.removeAllRanges();
			selection?.addRange(range);
			field.setSelectionRange(0, text.length);
		} else {
			field.select();
			field.setSelectionRange(0, text.length);
		}
		return document.execCommand('copy');
	} catch {
		return false;
	} finally {
		field.remove();
	}
}
