import '@testing-library/jest-dom';
import { afterEach } from 'vitest';
import { cleanup } from '@testing-library/react';

// Polyfill scrollIntoView and clipboard for jsdom
window.HTMLElement.prototype.scrollIntoView = () => {};
if (!navigator.clipboard) {
  navigator.clipboard = {
    writeText: () => Promise.resolve(),
  };
}

// Automatically cleanup after each test
afterEach(() => {
  cleanup();
  localStorage.clear();
});
