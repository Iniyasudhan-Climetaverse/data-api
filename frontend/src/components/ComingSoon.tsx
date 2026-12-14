// Marks a part of a screen whose backend is not built yet.
//   <ComingSoon />                    the small "Coming soon" tag
//   <ComingSoon note="..." block />   a grey line explaining what will happen there

export function ComingSoon({ note, block }: { note?: string; block?: boolean }) {
  if (!block) return <span className="soon" title={note}>Coming soon</span>;
  return (
    <p className="soon-block">
      <span className="soon">Coming soon</span>
      {note}
    </p>
  );
}
