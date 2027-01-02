import { useEffect, useId, useRef } from "react";

/** The question before something is deleted. The browser keeps the keyboard inside the window, and Escape closes it. */
export function Ask({ title, yes, onYes, onClose }: { title: string; yes: string; onYes: () => void; onClose: () => void }) {
  const box = useRef<HTMLDialogElement>(null);
  const id = useId();
  useEffect(() => { box.current?.showModal(); }, []);
  return (
    <dialog ref={box} className="ask" aria-labelledby={id} onClose={onClose}>
      <h2 id={id}>{title}</h2>
      <p>This cannot be undone.</p>
      <div className="row">
        <button className="plain" onClick={() => box.current?.close()}>Keep it</button>
        <button className="button red" onClick={() => { box.current?.close(); onYes(); }}>{yes}</button>
      </div>
    </dialog>
  );
}
