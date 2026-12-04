import { useId } from "react";

// A folded-map illustration, not a real destination or route.
export function RevisionLandscape() {
  const fold = useId();
  const outline = "M146 154 282 118 432 151 565 114V333L432 371 282 338 146 373Z";

  return (
    <svg
      className="revision-landscape"
      viewBox="140 108 442 293"
      preserveAspectRatio="xMidYMid meet"
      aria-hidden="true"
      focusable="false"
    >
      <defs>
        <clipPath id={fold}><path d={outline} /></clipPath>
      </defs>
      <path d={outline} transform="translate(0 6)" fill="#345e96" opacity=".85" />
      <g clipPath={`url(#${fold})`}>
        <path d="M140 110h435v270H140z" fill="#cfe2fb" />
        <path d="M282 110h150v268H282z" fill="#b3d4fa" />
        <path d="M432 110h138v268H432z" fill="#e0edfc" />
        <path d="M499 166a20 20 0 1 0 20 28 20 20 0 0 1-20-28Z" fill="var(--color-primary)" opacity=".85" />
        <path d="m132 328 123-101 53 44 76-79 147 133 51-23v84H132Z" fill="var(--color-accent)" opacity=".8" />
        <path d="m132 356 126-66 58 36 73-70 97 86 96-37v81H132Z" fill="#345e96" />
        <path d="M282 114v231m150-198v231" stroke="#eff6ff" strokeOpacity=".75" strokeWidth="2" />
        <path
          d="M175 346C210 344 221 313 260 322S309 344 347 319 391 306 416 311Q437 314 451 304"
          fill="none"
          stroke="#fff4dc"
          strokeWidth="2.4"
          strokeLinecap="round"
          strokeDasharray="4 5"
        />
        <circle cx="175" cy="346" r="3" fill="#fff4dc" />
        <path
          d="M451 304c-3-5-10-12-10-18a10 10 0 0 1 20 0c0 6-7 13-10 18Z"
          fill="#ffac37"
        />
        <circle cx="451" cy="286" r="3.7" fill="#345e96" />
      </g>
      <path d={outline} fill="none" stroke="#9bc4ef" strokeWidth="2.5" strokeLinejoin="round" />
      <g transform="translate(534 356)">
        <circle r="40" fill="#172f56" stroke="#bfdbfe" strokeWidth="2.5" />
        <path d="M0-32v5M0 27v5m-32-32h5m54 0h5" stroke="#bfdbfe" strokeLinecap="round" />
        <path d="m12-15-6 21-18 9 6-21Z" fill="#dbeafe" />
        <path d="m12-15-6 21-12-12Z" fill="var(--color-accent)" />
      </g>
    </svg>
  );
}
