export function BrandMark({ className = '' }: { className?: string }) {
  return <img className={`brand-symbol ${className}`} src="/brand/ipshakti-mark.png" alt="" width={32} height={32} draggable={false}/>;
}

export function Brand({ className = '' }: { className?: string }) {
  return <a className={`brand ${className}`} href="/" aria-label="IPShakti home"><BrandMark/><span>IPShakti</span></a>;
}
