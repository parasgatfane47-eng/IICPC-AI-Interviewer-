import React from "react";
// Layered ridgelines drawn for the session panel. Seeded noise keeps the artwork stable.
export default function Art() {
  let seed = 378;
  const random = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
  function ridge(y, fill, rough = 2) {
    let path = "M0 185";
    for (let x = 0; x <= 440; x += 2) {
      const i = Math.min(y.length - 2, Math.floor((x / 440) * (y.length - 1)));
      const t = (x / 440) * (y.length - 1) - i;
      path +=
        " L" +
        x +
        " " +
        (y[i] * (1 - t) + y[i + 1] * t + rough * random()).toFixed(1);
    }
    return <path d={path + " L440 185Z"} fill={fill} />;
  }
  const trees = (side, count) =>
    Array.from({ length: count }, (_, i) => {
      const x = random() * 152,
        h = (1 - x / 170) * (20 + random() * 64),
        y = 119 + x * 0.42 + random() * 27;
      return (
        <g
          key={i}
          transform={
            "translate(" +
            (side ? 440 - x : x) +
            " " +
            y +
            ") scale(" +
            h / 60 +
            ")"
          }
          fill="#2b2642"
        >
          <path d="M0 -60L-6 -39L-3 -41L-10 -27L-5 -30L-13 -16L-7 -18L-16 -4L-1 -7V4H1V-7L15 -4L8 -18L13 -16L5 -30L10 -27L3 -41L6 -39Z" />
        </g>
      );
    });
  return (
    <svg
      className="land"
      aria-hidden="true"
      viewBox="0 0 440 180"
      preserveAspectRatio="xMidYMid slice"
    >
      <defs>
        <linearGradient id="sky" x2="0" y2="1">
          <stop stopColor="#8a81bb" />
          <stop offset=".37" stopColor="#edabb2" />
          <stop offset=".75" stopColor="#ffcb94" />
        </linearGradient>
        <linearGradient id="lake" x2="0" y2="1">
          <stop stopColor="#ffd098" />
          <stop offset="1" stopColor="#c17a94" />
        </linearGradient>
      </defs>
      <path fill="url(#sky)" d="M0 0H440V180H0Z" />
      {Array.from({ length: 40 }, (_, i) => (
        <circle
          key={i}
          cx={random() * 440}
          cy={random() * 64}
          r={random() * 1.2}
          fill="#fff2e1"
        />
      ))}
      <circle cx="258" cy="80" r="43" fill="#ffedb6" />
      <path
        fill="#ffe9cb"
        opacity=".44"
        d="M0 53Q65 44 135 55H0M310 63Q365 55 440 58V64M155 73Q204 71 239 74H155"
      />
      {ridge(
        [100, 66, 84, 76, 95, 77, 88, 102, 89, 75, 85, 57, 89, 50, 82],
        "#bc7d9c",
      )}
      {ridge([63, 72, 89, 110, 94, 108, 119, 106, 91, 97, 74, 59], "#88648d")}
      {ridge([57, 84, 99, 117, 122, 128, 122, 109, 118, 97, 83, 75], "#584b78")}
      <path fill="url(#lake)" d="M0 128H440V180H0Z" />
      {Array.from({ length: 74 }, (_, i) => (
        <rect
          key={i}
          x={140 + random() * 185}
          y={129 + random() * 51}
          width={random() * 32}
          height=".9"
          fill="#ffdfae"
          opacity=".6"
        />
      ))}
      {ridge(
        [95, 118, 129, 135, 143, 192, 194, 146, 135, 133, 106],
        "#403653",
        1,
      )}
      {ridge(
        [120, 135, 148, 155, 172, 190, 189, 175, 151, 134, 119],
        "#2b2642",
        1,
      )}
      {trees(0, 60)}
      {trees(1, 55)}
      <path
        d="M144 44q6 -1 9 4q2 -6 9 -7m-34 15q4 -1 7 3q3 -5 7 -5m26 -25q4 -1 7 3q3 -5 6 -5"
        stroke="#483956"
        strokeWidth="1.6"
        fill="none"
      />
    </svg>
  );
}
