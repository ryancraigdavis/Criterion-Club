export function Trailer({ embed, title }: { embed: string; title: string }) {
  return (
    <div className="film-preview__trailer">
      <iframe
        src={embed}
        title={`${title} — trailer`}
        allow="autoplay; encrypted-media; picture-in-picture; fullscreen"
        referrerPolicy="strict-origin-when-cross-origin"
      />
    </div>
  )
}
