import { useMemo } from "react";

/** Escenografía: degradado + foco + viñeta + grano + polvo flotando. */
export default function CinematicBackground() {
  const particles = useMemo(
    () =>
      Array.from({ length: 26 }, (_, i) => ({
        id: i,
        left: `${(i * 3.87 + 7) % 100}%`,
        size: 2 + ((i * 7) % 3),
        duration: `${16 + ((i * 5) % 18)}s`,
        delay: `${-(i * 1.7) % 22}s`,
        opacity: 0.25 + ((i % 5) * 0.13),
      })),
    []
  );

  return (
    <div className="stage" aria-hidden="true">
      <div className="stage__gradient" />
      <div className="stage__spotlight" />
      {particles.map((p) => (
        <span
          key={p.id}
          className="particle"
          style={{
            left: p.left,
            bottom: "-10px",
            width: p.size,
            height: p.size,
            animationDuration: p.duration,
            animationDelay: p.delay,
            opacity: p.opacity,
          }}
        />
      ))}
      <div className="stage__vignette" />
      <div className="stage__grain" />
    </div>
  );
}
