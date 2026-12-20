export function Logo() {
  return (
    <svg width="35" height="35" viewBox="0 0 40 40" fill="none" aria-hidden>
      <defs>
        <linearGradient id="n" x2="1" y2="1">
          <stop stopColor="#46dfff" />
          <stop offset=".45" stopColor="#138aff" />
          <stop offset="1" stopColor="#5541ef" />
        </linearGradient>
        <linearGradient id="fold" x2="0" y2="1">
          <stop stopColor="#2152e8" />
          <stop offset=".5" stopColor="#54d6ff" />
          <stop offset="1" stopColor="#3776ff" />
        </linearGradient>
      </defs>
      <rect width="40" height="40" rx="12" fill="url(#n)" />
      <path
        d="M10 29V12Q10 7 14 12L26 28Q30 33 30 28V11"
        stroke="#fff"
        strokeWidth="4.5"
        strokeLinecap="round"
      />
      <path
        d="M12.4 14L16 18.7V26Q16 30 12.4 31"
        fill="url(#fold)"
        opacity=".65"
      />
    </svg>
  );
}
export function Orb() {
  return (
    <div className="orb">
      <svg viewBox="0 0 240 240" fill="none" aria-hidden>
        <defs>
          <radialGradient id="body" cx=".36" cy=".22" r=".83">
            {[
              "#fff",
              "#d3faff",
              "#79caff",
              "#587bf6",
              "#7544ed",
              "#eedbff",
            ].map((c, i) => (
              <stop
                key={c}
                offset={[0, 0.2, 0.47, 0.69, 0.91, 1][i]}
                stopColor={c}
              />
            ))}
          </radialGradient>
          <linearGradient id="wave" x1="0" y1="0" x2=".9" y2=".65">
            {[
              "#feffff",
              "#13dcff",
              "#126eff",
              "#584afa",
              "#a580ff",
              "#ffcdff",
            ].map((c, i) => (
              <stop key={c} offset={i / 5} stopColor={c} />
            ))}
          </linearGradient>
          <linearGradient id="glint" x2=".55" y2="1">
            <stop stopColor="#fff" />
            <stop offset=".3" stopColor="#ccffff" stopOpacity=".9" />
            <stop offset=".63" stopColor="#9cacff" stopOpacity=".25" />
            <stop offset="1" stopColor="#fff" />
          </linearGradient>
          <radialGradient id="rim">
            <stop offset=".72" stopColor="#ebffff" stopOpacity="0" />
            <stop offset=".93" stopColor="#d6fcff" stopOpacity=".3" />
            <stop offset=".98" stopColor="white" stopOpacity=".93" />
            <stop offset="1" stopColor="#a3dfff" />
          </radialGradient>
          <filter id="fog" x="-60%" y="-60%" width="220%" height="220%">
            <feGaussianBlur stdDeviation="10" />
          </filter>
          <filter id="soft">
            <feGaussianBlur stdDeviation="2.2" />
          </filter>
          <clipPath id="circ">
            <circle cx="120" cy="120" r="98" />
          </clipPath>
        </defs>
        <g clipPath="url(#circ)">
          <circle cx="120" cy="120" r="98" fill="url(#body)" />
          <g filter="url(#fog)">
            <ellipse cx="165" cy="65" rx="60" ry="43" fill="#8799ff" />
            <ellipse cx="59" cy="115" rx="44" ry="70" fill="#36edff" />
            <ellipse cx="151" cy="163" rx="70" ry="60" fill="#ab81ff" />
            <ellipse cx="182" cy="152" rx="37" ry="56" fill="#ffd5fa" />
          </g>
          <path
            d="M12 126C49 6 123 42 147 92S204 169 238 89V240H0Z"
            fill="url(#wave)"
            opacity=".58"
          />
          <path
            d="M7 149C61 199 131 42 193 67Q224 78 227 141Q199 87 135 151T7 149"
            fill="url(#glint)"
            opacity=".9"
          />
          <path
            d="M-2 104C69 221 143 33 233 109Q201 218 102 230T-2 104"
            fill="url(#wave)"
            opacity=".94"
          />
          <path
            d="M23 88C82 28 127 194 219 113C217 166 157 217 121 196C53 168 89 63 23 88"
            fill="url(#glint)"
            opacity=".84"
          />
          <g style={{ mixBlendMode: "screen" }}>
            {Array.from({ length: 21 }, (_, i) => (
              <path
                key={i}
                d={`M11 ${116 + i * 1.9} C78 ${221 - i * 3} 137 ${14 + i * 5} 227 ${112 + i * 1.9}`}
                stroke="white"
                strokeOpacity={0.7 / (1 + i * 0.5)}
                strokeWidth={i ? 0.8 : 1.8}
              />
            ))}
            <path
              d="M21 91C87 17 99 192 221 113"
              stroke="white"
              strokeWidth="3"
              filter="url(#soft)"
            />
            <path
              d="M24 91C82 17 103 196 221 113"
              stroke="white"
              strokeWidth="1.6"
            />
            <ellipse
              cx="96"
              cy="51"
              rx="45"
              ry="13"
              transform="rotate(-21 96 51)"
              fill="white"
              opacity=".88"
              filter="url(#soft)"
            />
            <path
              d="M39 164Q101 244 176 192"
              stroke="#b1deff"
              strokeWidth="10"
              filter="url(#fog)"
            />
          </g>
          <circle cx="120" cy="120" r="98" fill="url(#rim)" />
          <circle
            cx="120"
            cy="120"
            r="96"
            stroke="white"
            strokeOpacity=".85"
            strokeWidth="1.5"
          />
        </g>
      </svg>
    </div>
  );
}
export function Wallpaper() {
  return (
    <svg
      className="wall"
      preserveAspectRatio="none"
      viewBox="0 0 1500 900"
      aria-hidden
    >
      <defs>
        {[
          ["#72bdff", "#cfdfff", "#b1c6ff"],
          ["#98ecfc", "#accfff", "#9c90fe"],
          ["#8da4f9", "#f8fbff", "#98c8fa"],
        ].map((colors, i) => (
          <linearGradient key={i} id={"w" + i} x2="1" y2=".15">
            {colors.map((c, k) => (
              <stop key={k} offset={k * 0.5} stopColor={c} />
            ))}
          </linearGradient>
        ))}
        <linearGradient id="shine" x2="0" y2="1">
          <stop stopColor="white" />
          <stop offset="1" stopColor="white" stopOpacity="0" />
        </linearGradient>
        <filter id="wblur">
          <feGaussianBlur stdDeviation="5" />
        </filter>
      </defs>
      <g filter="url(#wblur)">
        <path
          d="M-20 470Q360 555 665 772T1520 419V920H-20"
          fill="url(#w0)"
          opacity=".44"
        />
        <path
          d="M-20 564C460 526 625 1093 1520 520V930H-30"
          fill="url(#w1)"
          opacity=".62"
        />
        <path
          d="M-20 688C532 405 840 1146 1530 648V920H-20"
          fill="url(#shine)"
          opacity=".75"
        />
        <path
          d="M-20 750C335 550 620 1072 1510 590V930H-20"
          fill="url(#w2)"
          opacity=".68"
        />
      </g>
      <path
        d="M-5 636C492 532 765 1125 1510 550V930H-5"
        fill="url(#shine)"
        opacity=".46"
      />
    </svg>
  );
}
