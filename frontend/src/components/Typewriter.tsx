import { useEffect, useState } from "react";

const reduced = () => !!window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;

/** Types each phrase, erases it, and moves on. Screen readers get all phrases at once. */
export function Typewriter({ phrases }: { phrases: string[] }) {
  const [index, setIndex] = useState(0);
  const [length, setLength] = useState(() => (reduced() ? phrases[0].length : 0));
  const [erasing, setErasing] = useState(false);
  const phrase = phrases[index];

  useEffect(() => {
    if (reduced()) return;
    const full = !erasing && length === phrase.length;
    const timer = setTimeout(
      () => {
        if (full) setErasing(true);
        else if (erasing && length === 0) {
          setErasing(false);
          setIndex((index + 1) % phrases.length);
        } else setLength(length + (erasing ? -1 : 1));
      },
      full ? 1800 : erasing ? 25 : 55,
    );
    return () => clearTimeout(timer);
  }, [length, erasing, index, phrase, phrases.length]);

  return (
    <>
      <span className="sr-only">{phrases.join(". ")}</span>
      <span aria-hidden="true">
        {phrase.slice(0, length)}
        <span className="caret" />
      </span>
    </>
  );
}
