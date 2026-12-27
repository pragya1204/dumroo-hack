import { useEffect, useRef, useState } from "react";

export default function SignIn({ onSignIn, onClose }) {
  const [typed, setTyped] = useState("");
  const [error, setError] = useState("");
  const dialog = useRef(null);
  useEffect(() => { dialog.current.showModal(); }, []);

  async function submit(event) {
    event.preventDefault();
    try {
      await onSignIn(typed.trim());
    } catch (problem) {
      setError(problem.status === 401 ? "That password isn't right. Check the terminal again." : problem.message);
    }
  }

  return (
    <dialog ref={dialog} className="sign-in" onClose={onClose}>
      <form onSubmit={submit}>
        <h2>Confirm you're the human</h2>
        <p>Only a person may start, stop or verify agents. Open the link shown in the terminal, or paste the password from the end of it.</p>
        <label>Human password<input type="password" value={typed} onChange={(e) => setTyped(e.target.value)} autoComplete="off" autoFocus /></label>
        {error && <p className="error" role="alert">{error}</p>}
        <div className="row end">
          <button type="button" className="quiet" onClick={() => dialog.current.close()}>Cancel</button>
          <button className="primary" disabled={!typed.trim()}>Continue</button>
        </div>
      </form>
    </dialog>
  );
}
