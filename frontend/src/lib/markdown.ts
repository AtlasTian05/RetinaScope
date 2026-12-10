import { marked } from "marked";
import DOMPurify from "dompurify";
marked.use({ renderer: { html: () => "" } });
export function markdown(value: string) {
  return DOMPurify.sanitize(marked.parse(value, { async: false }) as string, {
    FORBID_TAGS: ["img", "iframe", "form", "style", "script"],
    FORBID_ATTR: ["style"],
  });
}
