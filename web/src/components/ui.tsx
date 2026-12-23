"use client";

import { type ReactNode, useEffect, useRef, useState } from "react";

export function Problem({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <div className="problem" role="alert">
      <p>{message}</p>
      {onRetry && (
        <button type="button" onClick={onRetry}>
          Try again
        </button>
      )}
    </div>
  );
}

export function Skeleton({ lines = 4 }: { lines?: number }) {
  return (
    <div className="skeleton" role="status" aria-label="Loading">
      {Array.from({ length: lines }, (_, index) => (
        <span key={index} />
      ))}
    </div>
  );
}

/** A button that opens a small panel; Escape and a click elsewhere close it. */
export function Menu({
  label,
  icon,
  children,
  up = false,
  onClose,
}: {
  label: ReactNode;
  icon?: ReactNode;
  children: (close: () => void) => ReactNode;
  up?: boolean;
  onClose?: () => void;
}) {
  const [open, setOpen] = useState(false);
  const box = useRef<HTMLDivElement>(null);
  const button = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    if (!open) return;
    const outside = (event: PointerEvent) => {
      if (!box.current?.contains(event.target as Node)) setOpen(false);
    };
    const escape = (event: KeyboardEvent) => {
      if (event.key !== "Escape") return;
      event.stopPropagation();
      setOpen(false);
      button.current?.focus();
    };
    document.addEventListener("pointerdown", outside);
    document.addEventListener("keydown", escape, true);
    return () => {
      document.removeEventListener("pointerdown", outside);
      document.removeEventListener("keydown", escape, true);
    };
  }, [open]);

  const close = () => {
    setOpen(false);
    onClose?.();
  };
  return (
    <div className="menu" ref={box}>
      <button
        type="button"
        className="quiet"
        ref={button}
        aria-expanded={open}
        onClick={() => setOpen(!open)}
      >
        {icon}
        {label}
      </button>
      {open && <div className={up ? "panel up" : "panel"}>{children(close)}</div>}
    </div>
  );
}
