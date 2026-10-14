"use client";

import { useSyncExternalStore } from "react";

const subscribe = () => () => {};
const getClientSnapshot = () => true;
const getServerSnapshot = () => false;

/**
 * False during server rendering and the hydrating render, true afterwards in the browser.
 * Use it to keep components out of the server HTML when they generate values during render
 * (LeafyGreen Tabs makes random ids), which would otherwise mismatch on hydration.
 */
export const useIsClient = () => useSyncExternalStore(subscribe, getClientSnapshot, getServerSnapshot);
