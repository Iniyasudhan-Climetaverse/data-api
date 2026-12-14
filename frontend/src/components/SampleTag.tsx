// Small orange tag shown next to results made by a placeholder step (result.placeholder = true),
// so nobody mistakes the demo output for real results. It disappears once the real class is pasted in.

export function SampleTag({ placeholder }: { placeholder: boolean | undefined }) {
  if (!placeholder) return null;
  return (
    <span className="pill" style={{ background: 'var(--monitor-bg)', color: 'var(--monitor)' }} title="Made by a placeholder step, not the real logic yet">
      Sample result
    </span>
  );
}
