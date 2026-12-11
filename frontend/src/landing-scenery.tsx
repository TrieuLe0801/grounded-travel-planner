/// <reference types="vite/client" />
import { useCallback, useEffect, useRef, useState } from "react";

import type { Language } from "./i18n";

import photoInfo from "./landing-photos/manifest.json";

const photoUrls = import.meta.glob<string>("./landing-photos/*.webp", {
  eager: true,
  import: "default",
  query: "?url&no-inline",
});

const rotationDelay = 18_000;
const mobileQuery = "(max-width: 767px)";
const reducedMotionQuery = "(prefers-reduced-motion: reduce)";

const englishNames = [
  "Ha Giang · Tu San Canyon and Nho Que River",
  "Hanoi · Turtle Tower, Hoan Kiem Lake",
  "Ninh Binh · Trang An",
  "Hue · Ngo Mon Gate",
  "Da Nang · My Khe Beach",
  "Da Lat · Xuan Huong Lake",
  "Nha Trang · Nha Trang Bay",
  "Ho Chi Minh City · Ben Thanh Market",
  "Can Tho · Cai Rang Floating Market",
  "Ca Mau · Dat Mui",
] as const;

const photos = photoInfo.map((info, index) => ({
  ...info,
  en: englishNames[index],
  desktop: photoUrls[`./landing-photos/${info.key}.webp`],
  mobile: photoUrls[`./landing-photos/${info.key}-mobile.webp`],
}));

const copy = {
  vi: {
    section: "Ảnh nền điểm đến Việt Nam",
    picker: "Chọn ảnh nền",
    pause: "Tạm dừng ảnh nền",
    play: "Tự chuyển ảnh nền",
    crop: "Ảnh được thu nhỏ và cắt khung để hiển thị.",
    source: "Nguồn ảnh",
  },
  en: {
    section: "Vietnam destination background",
    picker: "Choose a background",
    pause: "Pause background rotation",
    play: "Play background rotation",
    crop: "Photo resized and cropped for display.",
    source: "Photo source",
  },
} as const;

function Picture({
  index,
  incoming,
  animate,
  initial,
  finish,
}: {
  index: number;
  incoming: boolean;
  animate: boolean;
  initial: boolean;
  finish?: () => void;
}) {
  const photo = photos[index];
  return (
    <picture
      className={
        incoming
          ? `landing-scenery-picture is-current${animate ? " is-entering" : ""}`
          : "landing-scenery-picture"
      }
      style={{ objectPosition: photo.focus }}
      onAnimationEnd={finish}
    >
      <source media={mobileQuery} srcSet={photo.mobile} />
      <img
        src={photo.desktop}
        alt=""
        fetchPriority={initial ? "high" : "auto"}
        decoding="async"
      />
    </picture>
  );
}

export function LandingScenery({ language }: { language: Language }) {
  const labels = copy[language];
  const [active, setActive] = useState(0);
  const [outgoing, setOutgoing] = useState<number | null>(null);
  const [playing, setPlaying] = useState(
    () => !window.matchMedia(reducedMotionQuery).matches,
  );
  const [visible, setVisible] = useState(() => !document.hidden);
  const [attempt, setAttempt] = useState(0);
  const generation = useRef(0);
  const searchOffset = useRef(1);
  const firstPhoto = useRef(true);
  const photo = photos[active];

  const show = useCallback(
    async (index: number) => {
      const ticket = ++generation.current;
      if (index === active) return true;
      const candidate = photos[index];
      const next = new Image();
      next.src = window.matchMedia(mobileQuery).matches
        ? candidate.mobile
        : candidate.desktop;
      try {
        await next.decode();
      } catch {
        return false;
      }
      if (ticket !== generation.current) return false;
      const animate = !window.matchMedia(reducedMotionQuery).matches;
      firstPhoto.current = false;
      setOutgoing(animate ? active : null);
      setActive(index);
      searchOffset.current = 1;
      return true;
    },
    [active],
  );

  useEffect(() => {
    const preference = window.matchMedia(reducedMotionQuery);
    const onMotionChange = (event: MediaQueryListEvent) => {
      if (event.matches) {
        generation.current++;
        setPlaying(false);
        setOutgoing(null);
      }
    };
    const onVisibilityChange = () => {
      if (document.hidden) generation.current++;
      setVisible(!document.hidden);
    };
    preference.addEventListener("change", onMotionChange);
    document.addEventListener("visibilitychange", onVisibilityChange);
    return () => {
      generation.current++;
      preference.removeEventListener("change", onMotionChange);
      document.removeEventListener("visibilitychange", onVisibilityChange);
    };
  }, []);

  useEffect(() => {
    if (!playing || !visible) return;
    let canceled = false;
    const timer = window.setTimeout(async () => {
      const index = (active + searchOffset.current) % photos.length;
      const success = await show(index);
      if (!success && !canceled) {
        searchOffset.current = (searchOffset.current % (photos.length - 1)) + 1;
        setAttempt((value) => value + 1);
      }
    }, rotationDelay);
    return () => {
      canceled = true;
      window.clearTimeout(timer);
    };
  }, [active, attempt, playing, show, visible]);

  // Keep both pictures mounted across the change so the old one stays visible
  // underneath the new one until the reveal finishes.
  const layers = outgoing === null ? [active] : [outgoing, active];

  return (
    <>
      <div className="landing-scenery" aria-hidden="true">
        {layers.map((index) => (
          <Picture
            key={index}
            index={index}
            incoming={index === active}
            animate={outgoing !== null}
            initial={firstPhoto.current}
            finish={
              index === active ? () => setOutgoing(null) : undefined
            }
          />
        ))}
        <div className="landing-scenery-wash" />
      </div>
      <aside className="landing-scenery-controls" aria-label={labels.section}>
        <div className="landing-scenery-picker">
          <select
            aria-label={labels.picker}
            value={active}
            onChange={(event) => {
              setPlaying(false);
              void show(Number(event.currentTarget.value));
            }}
          >
            {photos.map((item, index) => (
              <option key={item.key} value={index}>
                {language === "vi" ? item.place : item.en.split(" · ")[0]}
              </option>
            ))}
          </select>
          <button
            type="button"
            onClick={() => {
              generation.current++;
              setPlaying(!playing);
            }}
          >
            {playing ? labels.pause : labels.play}
          </button>
        </div>
        <div className="landing-scenery-credit">
          <strong>
            {language === "vi" ? `${photo.place} · ${photo.caption}` : photo.en}
          </strong>
          <span>
            <a
              href={photo.file}
              target="_blank"
              rel="noopener noreferrer"
              aria-label={`${labels.source}: ${photo.credit}`}
            >
              {photo.credit}
            </a>
            {" · "}
            <a href={photo.url} target="_blank" rel="noopener noreferrer">
              {photo.license}
            </a>
          </span>
          <small>{labels.crop}</small>
        </div>
      </aside>
    </>
  );
}
