export function Mark() {
  return (
    <svg
      width="31"
      height="34"
      viewBox="0 0 31 34"
      fill="none"
      aria-hidden="true"
    >
      <path
        fill="var(--gold)"
        d="M2 2h16a11 11 0 010 22h-5v-7h5a4 4 0 000-8H2Z"
      />
      <path fill="currentColor" d="M2 12h8v15l-8 5Z" />
      <path fill="#CC8F00" d="M2 2l8 7H2Z" />
    </svg>
  );
}

export function Capitol() {
  return (
    <svg
      className="art"
      viewBox="0 0 340 111"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.45"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      <circle cx="202" cy="55" r="38" fill="var(--gold)" stroke="none" />
      <path
        opacity=".45"
        d="M9 91l37-19 22 8 39-23 36 18M211 75l36-18 14 6 15-7 48 34M23 56h22q6-10 15-5 11-22 26-1h10m-38 6h57m140-13h14q9-16 21 0h17M259 49h23"
      />
      <path d="M100 25q5-1 8 4 3-6 9-6m-32 8q4 0 6 3 2-4 6-4m140-14q4 0 7 4 3-5 7-5" />
      <g fill="var(--surface)">
        {[32, 58, 83, 248, 273, 296].map((x, i) => (
          <g
            key={x}
            transform={
              "translate(" + x + " " + [78, 63, 71, 71, 61, 78][i] + ")"
            }
          >
            <path d="M0 18V0h12v18M4 5v1m4-1v1M4 10v1m4-1v1" />
          </g>
        ))}
        <path d="M93 98V71h154v27M90 71h160l-4-5H94ZM145 66V44h50v22M148 42q1-19 17-24v-6h10v6q16 5 17 24Z" />
        <path d="M170 12V5m-6 7q6-11 12 0m-15 8h18m-21 3h24m-25 18q0-11 10-18m16 18q0-11-10-18m-3 0v18M144 41h52v4h-52Zm4 8h44" />
        {Array.from({ length: 8 }, (_, i) => (
          <path key={i} d={"M" + (149 + 6 * i) + " 49v12"} />
        ))}
        <path d="M132 73l38-19 38 19Zm5 0v22h66V73m-68 3h70m-72 19h74m-78 3h82" />
        <circle cx="170" cy="65" r="2.8" />
        {Array.from({ length: 6 }, (_, i) => (
          <path key={i} d={"M" + (141 + i * 11) + " 77v16h3V77"} />
        ))}
        {[99, 109, 119, 129, 211, 221, 231, 241].map((x) => (
          <path key={x} d={"M" + x + " 77v6m0 5v5"} />
        ))}
        {[52, 74, 89, 250, 264, 287].map((x, i) => (
          <g
            key={x}
            transform={
              "translate(" + x + " 98) scale(" + (i % 2 ? 1 : 0.75) + ")"
            }
          >
            <path d="M0-40Q-13-6 0-7Q13-6 0-40ZM0 0v-20" />
          </g>
        ))}
        <path d="M14 98h312M38 102h73m19 0h94m14 0h60M106 107h46m30 0h25" />
      </g>
    </svg>
  );
}
