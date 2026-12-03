import * as xb from 'xrblocks';
import {FILM_ACTS, FILM_DURATION, formatTimecode} from '../constants.ts';
import type {CinemaPlaybackState} from '../types.ts';

export interface CinemaConsoleCallbacks {
  onTogglePlay: () => void;
  onSeek: (timeSec: number) => void;
  onSelectAct: (actIndex: number) => void;
  onToggleAudio: () => void;
  onToggleBackdrop: () => void;
  onToggleCollapse: () => void;
}

const ACTIVE_ACT_BG = 'rgba(235, 168, 72, 0.34)';
const IDLE_ACT_BG = 'rgba(225, 232, 245, 0.08)';
const SECONDARY_BG = 'rgba(225, 232, 245, 0.09)';

/**
 * Crisp Latin labels for UIButton (MSDF Inter font atlas does not contain CJK
 * glyphs, whereas UIText uses automatic canvas Unicode fallback for Chinese).
 */
const ACT_BUTTON_LABELS = [
  'I · DAWN',
  'II · RING',
  'III · PLANET',
  'IV · HORIZON',
  'V · MONOLITH',
];

/**
 * Low-profile Observation Deck Spatial Cinema Console (XR Blocks UICard).
 * Anchored below the horizon line so the 180° deep space panorama stays 100%
 * unobstructed, and supports a 1-click collapse to Cinema Zen Mode.
 */
export class CinemaConsole extends xb.UICard {
  private actHeading: xb.UIText;
  private actSubtitle: xb.UIText;
  private timecodeText: xb.UIText;
  private timelineSlider: xb.UISlider;
  private playButton: xb.UIButton;
  private audioButton: xb.UIButton;
  private backdropButton: xb.UIButton;
  private collapseButton: xb.UIButton;
  private actButtons: xb.UIButton[] = [];
  private bodyContainer: xb.UIPanel;
  private isScrubbing = false;

  constructor(callbacks: CinemaConsoleCallbacks) {
    const actHeading = new xb.UIText({
      text: `ACT ${FILM_ACTS[0].code} · ${FILM_ACTS[0].title}`,
      style: {
        fontSize: 22,
        fontWeight: 'bold',
        color: '#f5f7fb',
      },
    });

    const timecodeText = new xb.UIText({
      text: `00:00 / ${formatTimecode(FILM_DURATION)}`,
      style: {
        fontSize: 16,
        color: '#b8c4d9',
        textAlign: 'right',
      },
    });

    const collapseButton = new xb.UIButton({
      label: 'HIDE',
      icon: 'expand_more',
      ariaLabel: 'Collapse or expand console',
      style: {
        height: 36,
        paddingLeft: 14,
        paddingRight: 14,
        fontSize: 14,
        backgroundColor: SECONDARY_BG,
        color: '#e5ecf7',
      },
      onClick: () => callbacks.onToggleCollapse(),
    });

    const headerRow = new xb.UIPanel({
      style: {
        width: '100%',
        flexDirection: 'row',
        justifyContent: 'space-between',
        alignItems: 'center',
        gap: 12,
      },
      children: [
        actHeading,
        new xb.UIPanel({
          style: {
            flexDirection: 'row',
            alignItems: 'center',
            gap: 12,
          },
          children: [timecodeText, collapseButton],
        }),
      ],
    });

    const actSubtitle = new xb.UIText({
      text: FILM_ACTS[0].subtitle,
      style: {
        width: '100%',
        fontSize: 14,
        color: '#9db0cc',
      },
    });

    const timelineSlider = new xb.UISlider({
      ariaLabel: 'Film timeline scrubber',
      min: 0,
      max: FILM_DURATION,
      step: 0.5,
      value: 0,
      style: {
        width: '100%',
        height: 28,
      },
      onInput: (val: number) => {
        this.isScrubbing = true;
        callbacks.onSeek(val);
      },
      onChange: (val: number) => {
        this.isScrubbing = false;
        callbacks.onSeek(val);
      },
    });

    const actButtons = FILM_ACTS.map(
      (act, idx) =>
        new xb.UIButton({
          label: ACT_BUTTON_LABELS[idx] ?? `ACT ${act.code}`,
          ariaLabel: `Jump to Act ${act.code} ${act.title}`,
          style: {
            flexGrow: 1,
            flexBasis: 0,
            height: 38,
            fontSize: 13,
            backgroundColor: idx === 0 ? ACTIVE_ACT_BG : IDLE_ACT_BG,
            color: idx === 0 ? '#ffdfa8' : '#d8e1f0',
          },
          onClick: () => callbacks.onSelectAct(idx),
        }),
    );

    const chaptersRow = new xb.UIPanel({
      style: {
        width: '100%',
        flexDirection: 'row',
        gap: 6,
      },
      children: actButtons,
    });

    const playButton = new xb.UIButton({
      label: 'PAUSE',
      icon: 'pause',
      ariaLabel: 'Play or pause film',
      style: {
        flexGrow: 1,
        flexBasis: 0,
        height: 42,
        fontSize: 14,
      },
      onClick: () => callbacks.onTogglePlay(),
    });

    const audioButton = new xb.UIButton({
      label: 'SCORE OFF',
      icon: 'volume_off',
      ariaLabel: 'Toggle procedural space score',
      style: {
        flexGrow: 1,
        flexBasis: 0,
        height: 42,
        fontSize: 14,
        backgroundColor: SECONDARY_BG,
        color: '#e5ecf7',
      },
      onClick: () => callbacks.onToggleAudio(),
    });

    const backdropButton = new xb.UIButton({
      label: 'VR SPACE',
      icon: 'public',
      ariaLabel: 'Switch between VR deep space and AR passthrough',
      style: {
        flexGrow: 1,
        flexBasis: 0,
        height: 42,
        fontSize: 14,
        backgroundColor: SECONDARY_BG,
        color: '#e5ecf7',
      },
      onClick: () => callbacks.onToggleBackdrop(),
    });

    const exitButton = new xb.UIExitButton({
      style: {
        height: 42,
      },
    });

    const controlsRow = new xb.UIPanel({
      style: {
        width: '100%',
        flexDirection: 'row',
        gap: 8,
        alignItems: 'center',
      },
      children: [playButton, audioButton, backdropButton, exitButton],
    });

    const bodyContainer = new xb.UIPanel({
      style: {
        width: '100%',
        flexDirection: 'column',
        gap: 10,
      },
      children: [actSubtitle, timelineSlider, chaptersRow, controlsRow],
    });

    super({
      size: {width: 0.9, height: 'auto'},
      manipulation: true,
      edge: true,
      style: {
        flexDirection: 'column',
        gap: 10,
        padding: 16,
        backgroundColor: 'rgba(10, 14, 24, 0.84)',
        borderRadius: 20,
      },
      children: [headerRow, bodyContainer],
    });

    this.name = 'Space Odyssey Cinema Console';
    this.position.set(0, 0.86, -1.18);
    this.rotation.x = -0.34;

    this.actHeading = actHeading;
    this.actSubtitle = actSubtitle;
    this.timecodeText = timecodeText;
    this.timelineSlider = timelineSlider;
    this.playButton = playButton;
    this.audioButton = audioButton;
    this.backdropButton = backdropButton;
    this.collapseButton = collapseButton;
    this.actButtons = actButtons;
    this.bodyContainer = bodyContainer;
  }

  syncState(state: CinemaPlaybackState): void {
    const act = FILM_ACTS[state.currentActIndex] ?? FILM_ACTS[0];
    this.actHeading.text = `ACT ${act.code} · ${act.title}`;
    this.actSubtitle.text = act.subtitle;
    this.timecodeText.text = `${formatTimecode(state.currentTime)} / ${formatTimecode(state.duration)}`;

    if (!this.isScrubbing) {
      this.timelineSlider.value = state.currentTime;
    }

    this.playButton.label = state.playing ? 'PAUSE' : 'PLAY';
    this.playButton.icon = state.playing ? 'pause' : 'play_arrow';

    this.audioButton.label = state.audioEnabled ? 'SCORE ON' : 'SCORE OFF';
    this.audioButton.icon = state.audioEnabled ? 'volume_up' : 'volume_off';

    this.backdropButton.label = state.vrBackdropEnabled ? 'VR SPACE' : 'AR MIXED';
    this.backdropButton.icon = state.vrBackdropEnabled ? 'public' : 'view_in_ar';

    this.bodyContainer.visible = !state.consoleCollapsed;
    this.collapseButton.label = state.consoleCollapsed ? 'SHOW' : 'HIDE';
    this.collapseButton.icon = state.consoleCollapsed ? 'expand_less' : 'expand_more';

    for (let i = 0; i < this.actButtons.length; i++) {
      const isCurrent = i === state.currentActIndex;
      this.actButtons[i].style.backgroundColor = isCurrent ? ACTIVE_ACT_BG : IDLE_ACT_BG;
      this.actButtons[i].style.color = isCurrent ? '#ffdfa8' : '#d8e1f0';
    }
  }
}
