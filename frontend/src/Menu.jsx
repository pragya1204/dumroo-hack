import { useEffect, useRef } from "react";
import { ChevronDown } from "lucide-react";

// A button that opens a small floating list. It closes when you click elsewhere or press Escape.
export default function Menu({ label, icon: Icon, className = "", children }) {
  const box = useRef(null);
  useEffect(() => {
    const close = (event) => {
      const outside = event.type === "pointerdown" && !box.current?.contains(event.target);
      if (box.current && (outside || event.key === "Escape")) box.current.open = false;
    };
    document.addEventListener("pointerdown", close);
    document.addEventListener("keydown", close);
    return () => { document.removeEventListener("pointerdown", close); document.removeEventListener("keydown", close); };
  }, []);
  return (
    <details className={`menu ${className}`} ref={box}>
      <summary>{Icon && <Icon size={17} />}<span>{label}</span><ChevronDown size={15} className="arrow" /></summary>
      <div className="menu-list" onClick={(event) => event.target.closest("a") && (box.current.open = false)}>{children}</div>
    </details>
  );
}
