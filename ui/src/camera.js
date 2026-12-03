import {mediaPath} from './api.js';

export const CAMERAS = {driver: 'Driver camera', cabin: 'Cabin camera'};
export const basisLabel = (basis) => ({
  receipt_only: 'Laptop receipt time only',
  calibrated_estimate: 'Estimated capture time',
  mapped_capture: 'Estimated capture time',
})[basis] || 'Not measured';
export const ms = (value) => Number.isFinite(value) ? `${Math.round(value * 10) / 10} ms` : 'Not measured';

export function decodeAge(receipt, now) {
  if (receipt == null || !/^\d+(?:\.\d+)?$/.test(receipt)) return null;
  const value = now - Number(receipt);
  return Number.isFinite(value) && value >= 0 ? value : null;
}

export function eventEvidence(event) {
  if (!Array.isArray(event?.evidence)) return [];
  return event.evidence
    .filter(item => item && Object.hasOwn(CAMERAS, item.camera))
    .map(item => ({
      ...item,
      image: ['matched', 'approximate'].includes(item.status) ? mediaPath(item.url) : null,
    }));
}
