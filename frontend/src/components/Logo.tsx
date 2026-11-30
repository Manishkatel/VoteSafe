import eagle from '../assets/eagle.png'

interface Props {
  size?: number
  onDark?: boolean
  still?: boolean
}

/** VoteSafe mark: the Golden Eagle dropping a ballot into a ballot box. */
export default function Logo({ size = 44, onDark = false, still = false }: Props) {
  const cls = ['logo', onDark ? 'on-dark' : '', still ? 'still' : ''].join(' ')
  return (
    <svg className={cls} width={size * 1.35} height={size} viewBox="0 0 135 100" role="img"
      aria-label="VoteSafe logo">
      <image className="logo-eagle" href={eagle} x="0" y="0" width="104" height="54" />
      <g className="logo-ballot">
        <rect x="93" y="50" width="17" height="21" rx="2" fill="#fff" stroke="#0b0b0b" strokeWidth="2.2" />
        <path d="M97 61l3.2 3.4 6-7" fill="none" stroke="#0b0b0b" strokeWidth="2.6"
          strokeLinecap="round" strokeLinejoin="round" />
      </g>
      <rect x="80" y="76" width="44" height="22" rx="4" fill="#0b0b0b" stroke="#ffd046" strokeWidth="2" />
      <rect x="91" y="72.5" width="22" height="6" rx="3" fill="#ffd046" stroke="#0b0b0b" strokeWidth="1.6" />
      <rect x="95" y="74.5" width="14" height="2" rx="1" fill="#0b0b0b" />
    </svg>
  )
}
