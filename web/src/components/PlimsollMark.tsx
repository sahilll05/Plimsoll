interface PlimsollMarkProps {
  className?: string;
}

export function PlimsollMark({ className = "w-8 h-8" }: PlimsollMarkProps) {
  return (
    <svg
      viewBox="0 0 64 64"
      fill="none"
      className={className}
      aria-hidden="true"
    >
      <rect width="64" height="64" rx="14" fill="#0A121C" />
      <rect
        x="1"
        y="1"
        width="62"
        height="62"
        rx="13"
        stroke="rgba(56, 189, 248, 0.25)"
        strokeWidth="1.5"
      />
      <path
        d="M11 19V11H19M53 19V11H45M11 45V53H19M53 45V53H45"
        stroke="#38BDF8"
        strokeOpacity="0.65"
        strokeWidth="1.8"
        strokeLinecap="round"
      />
      <circle cx="32" cy="32" r="13.5" stroke="#E9F0F6" strokeWidth="2.8" />
      <line
        x1="12"
        y1="32"
        x2="52"
        y2="32"
        stroke="#38BDF8"
        strokeWidth="3.2"
        strokeLinecap="round"
      />
      <line
        x1="47.5"
        y1="24"
        x2="52"
        y2="24"
        stroke="#D8B26E"
        strokeWidth="2"
        strokeLinecap="round"
      />
      <line
        x1="47.5"
        y1="40"
        x2="52"
        y2="40"
        stroke="#6E839B"
        strokeWidth="2"
        strokeLinecap="round"
      />
      <circle
        cx="32"
        cy="32"
        r="2.6"
        fill="#0A121C"
        stroke="#38BDF8"
        strokeWidth="1.8"
      />
    </svg>
  );
}
