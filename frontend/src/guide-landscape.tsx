// Editorial illustrations for the open half of each landing guide row.
// These are decorative travel motifs, not maps or photos of real places.
export function GuideLandscape({ step }: { step: 1 | 2 | 3 | 4 | 5 }) {
  return (
    <svg className="guide-landscape" viewBox="0 0 480 250" aria-hidden="true" focusable="false">
      <path d="M59 155C31 113 56 66 108 48c52-18 91 2 135-18 52-23 115-13 153 30 33 37 43 92 2 127-44 38-105 16-153 32-73 25-146-3-186-64Z" fill="#e5effc" />
      <g fill="none" stroke="#bad1eb" strokeWidth="1.4">
        <path d="M28 177c58 10 65-49 117-42 47 6 57 63 112 58 69-6 108-50 195-33" />
        <path d="M23 190c67 15 76-48 124-43 40 4 54 60 110 55 72-7 109-49 200-32" />
        <path d="M46 202c65 1 65-48 107-43 34 4 49 56 105 51 69-6 113-46 182-31" />
        <path d="M92 71c27-18 44-16 69-13m163 137c37-10 66-21 93-19M59 121c-4-18 2-30 10-40" />
      </g>
      <g stroke="#7599cb" strokeWidth="2" strokeLinecap="round">
        <path d="M78 76v14m-7-7h14m314-9v18m-9-9h18M103 183v12m-6-6h12" />
        <path d="M355 47h23m-11.5-11.5v23" />
      </g>
      <g fill="#88a9d5"><circle cx="69" cy="139" r="3" /><circle cx="117" cy="67" r="2.5" /><circle cx="414" cy="131" r="3" /><circle cx="372" cy="188" r="3" /></g>
      <path d="M92 159c32-30 58-1 89-19 27-15 9-50 36-62 42-20 70 74 119 51 23-11 30-37 53-42" fill="none" stroke="#7b9fd2" strokeWidth="2" strokeDasharray="5 7" strokeLinecap="round" />

      {step === 1 && <g stroke="#345e96" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
        <g transform="rotate(-10 216 127)">
          <rect x="165" y="88" width="103" height="96" rx="15" fill="#a8c9f1" />
          <path d="M199 88v-9a7 7 0 0 1 7-7h22a7 7 0 0 1 7 7v9m-55 96v6m72-6v6m-64-82v59m58-59v59" fill="none" />
          <rect x="198" y="120" width="35" height="24" rx="4" fill="#fff1cd" stroke="#b77530" />
          <path d="M206 137l7-9 5 6 5-3 4 6" fill="none" stroke="#b77530" />
        </g>
        <g transform="rotate(13 287 144)">
          <rect x="264" y="106" width="57" height="79" rx="6" fill="#fcfeff" />
          <circle cx="293" cy="141" r="13" fill="#e5effc" />
          <path d="M280 141h26m-13-13c-7 7-7 19 0 26 7-7 7-19 0-26m-13 35h26" fill="none" />
        </g>
        <path d="m320 70 29-12-14 27-4-10-11-5Z" fill="#ffdda2" stroke="#a86a33" />
      </g>}

      {step === 2 && <g stroke="#345e96" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
        <path d="m137 116 58-20 55 15 61-20 19 75-61 20-57-17-58 20-17-73Z" fill="#fcfeff" />
        <path d="m195 96 17 73 57 17-19-75Z" fill="#c5dcf7" />
        <path d="M163 151c31-36 42 16 74-7 17-12 22-22 58-22" fill="none" stroke="#28797e" strokeDasharray="4 6" />
        <path d="M271 90c0-11 8-20 20-20s20 9 20 20c0 13-20 33-20 33s-20-20-20-33Z" fill="#ffdda2" stroke="#a86a33" />
        <circle cx="291" cy="90" r="6" fill="#fff5da" stroke="#a86a33" />
        <circle cx="173" cy="81" r="29" fill="#e9f5ff" />
        <path d="m163 91 6-15 14-6-6 15-14 6Z" fill="#8dcbd0" stroke="#28797e" />
      </g>}

      {step === 3 && <g stroke="#345e96" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
        <circle cx="310" cy="89" r="18" fill="#ffdda2" stroke="#b77530" />
        <path d="m145 158 55-76 37 47 24-31 59 60Z" fill="#b4d6f5" />
        <path d="m183 106 17-24 19 24-11-3-8 7-9-8-8 4Z" fill="#fff" />
        <path d="m119 165 49-49 46 49Z" fill="#b8ded8" stroke="#4a858c" />
        <g transform="rotate(-8 264 162)">
          <path d="M226 141h19l7-10h27l7 10h14a9 9 0 0 1 9 9v29a9 9 0 0 1-9 9h-74a9 9 0 0 1-9-9v-29a9 9 0 0 1 9-9Z" fill="#f9fdff" />
          <circle cx="264" cy="164" r="15" fill="#adcff2" />
          <circle cx="264" cy="164" r="7" fill="#e4f2ff" />
          <path d="M290 152h7" />
        </g>
      </g>}

      {step === 4 && <g stroke="#345e96" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
        <path d="M109 149h255m-245 0 29-40h187l19 40" fill="#cbdef5" />
        <path d="M152 103v-23h170v23m-154-23 25-20h89l23 20" fill="#fff4db" stroke="#a86a33" />
        <path d="M145 112h194l-19 26h-154Z" fill="#fff" />
        <path d="m179 112 5 26m19-26 2 26m23-26v26m23-26-2 26m26-26-5 26m30-26-9 26" stroke="#7298c6" />
        <ellipse cx="246" cy="183" rx="67" ry="13" fill="#cae1f9" />
        <path d="M210 152h61v15c-2 13-12 17-31 17-20 0-28-5-30-17v-15Z" fill="#fff" />
        <path d="M271 155h9a8 8 0 1 1 0 16h-10m-40-26c-8-8 7-11 0-22m15 21c-8-8 7-11 0-22" fill="none" stroke="#28797e" />
      </g>}

      {step === 5 && <g stroke="#345e96" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
        <g transform="rotate(12 265 127)">
          <rect x="209" y="67" width="119" height="126" rx="9" fill="#bcd8f6" />
          <path d="M301 68v45l-14-9-13 9V68" fill="#ffdda2" stroke="#a86a33" />
          <path d="M227 167h77m-77 10h41" />
        </g>
        <g transform="rotate(-12 201 138)">
          <rect x="139" y="98" width="124" height="82" rx="7" fill="#fcfeff" />
          <path d="M150 158l25-30 20 20 17-14 40 24v10H150Z" fill="#b8ded8" stroke="#4a858c" />
          <circle cx="211" cy="120" r="9" fill="#ffdda2" stroke="#b77530" />
          <path d="M229 110h19v12h-19z" fill="#d7e8fb" />
        </g>
        <path d="M345 139v22m-11-11h22" stroke="#a86a33" />
      </g>}
    </svg>
  );
}
