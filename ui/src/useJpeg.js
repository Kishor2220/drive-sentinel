import {useEffect, useState} from 'react';
import {decodeAge} from './camera.js';

const MIN_PERIOD_MS = 125;
const FETCH_TIMEOUT_MS = 1100;

export function useJpeg(url) {
  const [view, setView] = useState(null);
  useEffect(() => {
    setView(null);
    if (!url) return;
    let stopped = false, retry, controller, activeUrl, lastSeq, smoothAge;
    const frame = async () => {
      const started = performance.now();
      controller = new AbortController();
      const timeout = setTimeout(() => controller.abort(), FETCH_TIMEOUT_MS);
      let pendingUrl;
      try {
        const response = await fetch(url, {cache: 'no-store', signal: controller.signal});
        if (!response.ok || response.headers.get('Content-Type')?.split(';')[0] !== 'image/jpeg') {
          throw new Error('No current JPEG frame');
        }
        const seq = response.headers.get('X-Frame-Seq');
        if (seq && seq === lastSeq) {
          await response.body?.cancel();
          return;
        }
        const bytes = await response.blob();
        if (!bytes.size || stopped) return;
        pendingUrl = URL.createObjectURL(bytes);
        const image = new Image();
        image.src = pendingUrl;
        await image.decode();
        if (stopped) return;
        const receipt = response.headers.get('X-Receipt-Unix-Ms');
        const age = decodeAge(receipt, Date.now());
        if (age != null) smoothAge = smoothAge == null ? age : smoothAge * 0.75 + age * 0.25;
        if (activeUrl) URL.revokeObjectURL(activeUrl);
        activeUrl = pendingUrl;
        pendingUrl = null;
        lastSeq = seq;
        setView({endpoint:url, image:activeUrl, width:image.naturalWidth, height:image.naturalHeight, age:age == null ? null : smoothAge, seq, receipt: receipt != null && /^\d+(?:\.\d+)?$/.test(receipt) ? Number(receipt) : null});
      } catch {
        if (!stopped) {
          if (activeUrl) URL.revokeObjectURL(activeUrl);
          activeUrl = null;
          lastSeq = null;
          smoothAge = null;
          setView({endpoint:url, error:true});
        }
      } finally {
        if (pendingUrl) URL.revokeObjectURL(pendingUrl);
        clearTimeout(timeout);
        if (!stopped) retry = setTimeout(frame, Math.max(0, MIN_PERIOD_MS - (performance.now() - started)));
      }
    };
    frame();
    return () => {
      stopped = true;
      clearTimeout(retry);
      controller?.abort();
      if (activeUrl) URL.revokeObjectURL(activeUrl);
    };
  }, [url]);
  return view?.endpoint === url ? view : null;
}
