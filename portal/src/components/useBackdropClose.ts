import { useEffect, useRef, type RefObject } from 'react';

/**
 * Closes a modal when the backdrop itself is clicked: the press must start and end on the backdrop,
 * so a text selection dragged out of the dialog does not close it. Esc and the dialog's own buttons
 * stay the keyboard way to close.
 */
export function useBackdropClose(
  backdrop: RefObject<HTMLElement>,
  onClose: () => void,
  active = true,
) {
  const close = useRef(onClose);
  close.current = onClose;
  useEffect(() => {
    const el = backdrop.current;
    if (!active || !el) return;
    let downOnBackdrop = false;
    const onDown = (e: PointerEvent) => {
      downOnBackdrop = e.target === el;
    };
    const onClick = (e: MouseEvent) => {
      if (downOnBackdrop && e.target === el) close.current();
      downOnBackdrop = false;
    };
    el.addEventListener('pointerdown', onDown);
    el.addEventListener('click', onClick);
    return () => {
      el.removeEventListener('pointerdown', onDown);
      el.removeEventListener('click', onClick);
    };
  }, [backdrop, active]);
}
