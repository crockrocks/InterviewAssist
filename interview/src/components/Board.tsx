import {
  DndContext, DragOverlay, KeyboardCode, KeyboardSensor, MouseSensor, pointerWithin, rectIntersection, useDraggable, useDroppable,
  useSensor, useSensors, type CollisionDetection, type DragEndEvent, type KeyboardCoordinateGetter,
} from '@dnd-kit/core';
import { StickyNote } from 'lucide-react';
import { useState } from 'react';

import { isStale } from '../lib/applicants';
import { stageLabel, STAGES } from '../lib/format';
import type { ApplicantCard, Job, Stage } from '../lib/types';
import MoveMenu from './MoveMenu';
import { Score } from './ui';

interface Actions {
  open: (id: string) => void;
  move: (card: ApplicantCard, to: Stage) => void;
  selected: string[];
  toggle: (id: string) => void;
}

/** Arrow keys carry a picked-up card from one column to the next. */
const nextColumn: KeyboardCoordinateGetter = (event, { context, currentCoordinates }) => {
  const step = event.code === KeyboardCode.Right ? 1 : event.code === KeyboardCode.Left ? -1 : 0;
  if (!step) return undefined;
  event.preventDefault();
  const at = STAGES.findIndex((s) => s.id === context.over?.id);
  const target = STAGES[at + step];
  const column = target && context.droppableRects.get(target.id);
  return column ? { x: column.left + 8, y: currentCoordinates.y } : undefined;
};

const underPointer: CollisionDetection = (args) => {
  const hits = pointerWithin(args);
  return hits.length ? hits : rectIntersection(args);
};

export default function Board({ job, cards, ...actions }: { job: Job; cards: ApplicantCard[] } & Actions) {
  const [dragged, setDragged] = useState<ApplicantCard | null>(null);
  // No touch sensor: on a phone, swiping scrolls the board and the Move menu does the rest.
  const sensors = useSensors(
    useSensor(MouseSensor, { activationConstraint: { distance: 6 } }),
    useSensor(KeyboardSensor, {
      coordinateGetter: nextColumn,
      keyboardCodes: { start: [KeyboardCode.Space], cancel: [KeyboardCode.Esc], end: [KeyboardCode.Space, KeyboardCode.Enter] },
    }),
  );
  const nameOf = (id: string | number) => cards.find((c) => c.id === id)?.profile.name ?? 'Candidate';
  const drop = ({ active, over }: DragEndEvent) => {
    setDragged(null);
    const card = cards.find((c) => c.id === active.id);
    if (card && over && over.id !== card.stage) actions.move(card, over.id as Stage);
  };

  return (
    <DndContext sensors={sensors} collisionDetection={underPointer} onDragEnd={drop} onDragCancel={() => setDragged(null)}
      onDragStart={({ active }) => setDragged(cards.find((c) => c.id === active.id) ?? null)}
      accessibility={{
        screenReaderInstructions: { draggable: 'Press Enter to open. Press Space to pick up, the left and right arrows to change stage, Space to drop, Escape to cancel.' },
        announcements: {
          onDragStart: ({ active }) => `Picked up ${nameOf(active.id)}.`,
          onDragOver: ({ active, over }) => (over ? `${nameOf(active.id)} is over ${stageLabel(over.id as Stage)}.` : undefined),
          onDragEnd: ({ active, over }) => (over ? `${nameOf(active.id)} dropped in ${stageLabel(over.id as Stage)}.` : 'Dropped outside the board.'),
          onDragCancel: ({ active }) => `Cancelled. ${nameOf(active.id)} stays where they were.`,
        },
      }}>
      <div className="relative -mx-4 flex snap-x scroll-px-4 gap-3 overflow-x-auto px-4 pb-4 sm:-mx-6 sm:scroll-px-6 sm:px-6">
        {STAGES.map((s) => <Column key={s.id} id={s.id} label={s.label} job={job} cards={cards.filter((c) => c.stage === s.id)} {...actions} />)}
      </div>
      <DragOverlay dropAnimation={null}>
        {dragged && <div className="card rotate-1 cursor-grabbing p-3 shadow-pop"><Summary card={dragged} job={job} /></div>}
      </DragOverlay>
    </DndContext>
  );
}

function Column({ id, label, job, cards, ...actions }: { id: Stage; label: string; job: Job; cards: ApplicantCard[] } & Actions) {
  const { setNodeRef, isOver } = useDroppable({ id });
  return (
    <section ref={setNodeRef} aria-label={`${label}, ${cards.length} ${cards.length === 1 ? 'candidate' : 'candidates'}`}
      className={`flex min-h-72 w-64 shrink-0 snap-start flex-col rounded-lg lg:w-auto lg:min-w-[11.5rem] lg:flex-1 lg:shrink p-2 transition-colors ${isOver ? 'bg-accent/15' : 'bg-sunken'}`}>
      <h2 className="flex justify-between px-1.5 pb-2 pt-1 text-[13px]">{label}<span className="tabular-nums text-muted">{cards.length}</span></h2>
      <ul className="space-y-2">{cards.map((c) => <Card key={c.id} card={c} job={job} {...actions} />)}</ul>
    </section>
  );
}

function Card({ card, job, open, move, selected, toggle }: { card: ApplicantCard; job: Job } & Actions) {
  const { setNodeRef, listeners, attributes, isDragging } = useDraggable({ id: card.id });
  return (
    <li className={`card ${isDragging ? 'opacity-40' : ''}`}>
      <button ref={setNodeRef} {...listeners} {...attributes} onClick={() => open(card.id)}
        className="block w-full cursor-pointer rounded-t-lg p-3 pb-1.5 text-left hover:bg-sunken/50">
        <Summary card={card} job={job} />
      </button>
      <div className="flex items-center justify-between px-3 pb-2">
        <label className="flex items-center gap-1.5 text-xs text-muted">
          <input type="checkbox" className="accent-[rgb(var(--accent))]" checked={selected.includes(card.id)} onChange={() => toggle(card.id)} />
          Compare<span className="sr-only"> {card.profile.name}</span>
        </label>
        <MoveMenu compact stage={card.stage} name={card.profile.name} onMove={(to) => move(card, to)} />
      </div>
    </li>
  );
}

function Summary({ card, job }: { card: ApplicantCard; job: Job }) {
  return (
    <>
      <span className="flex items-start justify-between gap-2">
        <span className="font-medium">{card.profile.name}</span>
        <Score screening={card.screening} stale={isStale(card.screening, job)} />
      </span>
      <span className="block truncate text-xs text-muted">{card.profile.position || 'No title given'}</span>
      {card.noteCount > 0 && <span className="mt-1 inline-flex items-center gap-1 text-xs text-muted"><StickyNote size={12} />{card.noteCount} {card.noteCount === 1 ? 'note' : 'notes'}</span>}
    </>
  );
}
