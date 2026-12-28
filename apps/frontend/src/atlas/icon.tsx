const icons = {
  home: "M3 11L12 3l9 8M5 10v11h14V10M10 21v-7h4v7",
  shop: "M4 12v9h16v-9M2 9l3-6h14l3 6q0 5-5 2-2 3-5 0-3 3-5 0-5 3-5-2ZM9 21v-6h6v6",
  search: "M17 17l5 5M18 10a8 8 0 1 1-16 0 8 8 0 1 1 16 0",
  compare: "M3 5h7v14H3zM14 5h7v14h-7z",
  expand: "M4 10V4h6M20 14v6h-6M4 4l6 6M14 14l6 6",
  close: "M5 5l14 14M5 19L19 5",
  target: "M20 12a8 8 0 1 1-16 0 8 8 0 1 1 16 0M12 2v6m0 8v6M2 12h6m8 0h6",
  menu: "M3 5h18M3 12h18M3 19h18",
  fold: "M3 4h18v16H3zM9 4v16m8-11-3 3 3 3",
};
export function Icon({ name }: { name: keyof typeof icons }) {
  return (
    <svg
      aria-hidden="true"
      width="18"
      height="18"
      viewBox="0 0 24 24"
      stroke="currentColor"
      strokeWidth="1.9"
      strokeLinecap="round"
      strokeLinejoin="round"
      fill="none"
    >
      <path d={icons[name]} />
    </svg>
  );
}
export function Logo() {
  return (
    <span className="official" role="img" aria-label="Loconomy">
      <i />
      <i />
    </span>
  );
}
