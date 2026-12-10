let key = "";
export function setApiKey(value: string) {
  key = value;
}
export function headers(json = false): HeadersInit {
  return {
    ...(json ? { "Content-Type": "application/json" } : {}),
    ...(key ? { "X-API-Key": key } : {}),
  };
}
export async function checked(response: Response) {
  if (!response.ok) {
    let message = `请求失败（${response.status}）`;
    try {
      const data = await response.json();
      if (typeof data.detail === "string") message = data.detail;
    } catch {
      /* Non-JSON error. */
    }
    throw new Error(message);
  }
  return response;
}
export async function api<T>(
  path: string,
  options: RequestInit = {},
): Promise<T> {
  const json = typeof options.body === "string";
  const response = await checked(
    await fetch("/api/v1" + path, {
      ...options,
      headers: { ...headers(json), ...options.headers },
    }),
  );
  return response.status === 204 ? (undefined as T) : response.json();
}
export async function mediaBlob(path: string, signal?: AbortSignal) {
  return (
    await checked(await fetch(path, { headers: headers(), signal }))
  ).blob();
}
export async function download(path: string, filename: string) {
  const blob = await mediaBlob("/api/v1" + path);
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
export function message(error: unknown) {
  return error instanceof Error ? error.message : "请求失败";
}
