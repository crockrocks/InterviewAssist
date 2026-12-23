import { Menu, MenuButton, MenuItem, MenuItems } from '@headlessui/react';
import { ChevronDown } from 'lucide-react';

import { stageLabel, STAGES } from '../lib/format';
import type { Stage } from '../lib/types';

export default function MoveMenu({ stage, name, onMove, compact }: { stage: Stage; name: string; onMove: (to: Stage) => void; compact?: boolean }) {
  if (stage === 'withdrawn') return <span className="tag">Withdrawn</span>;
  return (
    <Menu>
      <MenuButton aria-label={`Move ${name}, now in ${stageLabel(stage)}`}
        className={compact ? 'inline-flex items-center gap-0.5 rounded px-1.5 py-1 text-xs text-muted hover:bg-sunken hover:text-ink' : 'btn'}>
        {compact ? 'Move' : stageLabel(stage)}<ChevronDown size={13} />
      </MenuButton>
      <MenuItems anchor={{ to: 'bottom end', gap: 4 }} className="menu">
        {STAGES.filter((s) => s.id !== stage).map((s) => (
          <MenuItem key={s.id}>
            <button className={`menu-item ${s.id === 'rejected' ? 'text-bad' : ''}`} onClick={() => onMove(s.id)}>{s.label}</button>
          </MenuItem>
        ))}
      </MenuItems>
    </Menu>
  );
}
