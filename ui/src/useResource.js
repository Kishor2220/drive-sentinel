import { useEffect, useState } from "react";
import { request } from "./api.js";

// A late response for a previous selection must never populate the current inspector.
export function useResource(path, revision = 0) {
  const [result, setResult] = useState(null);
  useEffect(() => {
    let current = true;
    if (path)
      request(path)
        .then((value) => {
          if (current) setResult({ path, revision, value, at: new Date() });
        })
        .catch((error) => {
          if (current) setResult({ path, revision, error: error.message });
        });
    return () => {
      current = false;
    };
  }, [path, revision]);
  return result?.path === path && result.revision === revision ? result : {};
}
