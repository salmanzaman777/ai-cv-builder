import "@testing-library/jest-dom/vitest";

// The stand-in browser of the tests cannot open a <dialog>. This is the part of it that the pages use.
HTMLDialogElement.prototype.showModal = function () { this.open = true; };
HTMLDialogElement.prototype.close = function () { this.open = false; this.dispatchEvent(new Event("close")); };
