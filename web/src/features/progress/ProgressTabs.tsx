import { NavLink } from "react-router";

/** Progress and History share a dock destination, and a switch at the top of each. */
export function ProgressTabs() {
  return (
    <nav aria-label="Progress and history" className="mb-6 flex gap-1.5">
      {[
        { to: "/progress", label: "Progress" },
        { to: "/history", label: "History" },
      ].map((tab) => (
        <NavLink key={tab.to} to={tab.to} viewTransition className={({ isActive }) => `chip ${isActive ? "!border-ink !bg-ink !text-ground" : ""}`}>
          {tab.label}
        </NavLink>
      ))}
    </nav>
  );
}
