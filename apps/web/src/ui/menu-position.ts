/** Tính vị trí mở menu theo trigger và kích thước cửa sổ để không bị tràn mép. */
export interface TriggerRect {
  left: number;
  right: number;
  top: number;
  bottom: number;
}

export interface MenuSize {
  width: number;
  height: number;
}

export interface ViewportSize {
  width: number;
  height: number;
}

export interface MenuPosition {
  left: number;
  top: number;
  maxHeight: number;
}

const TRIGGER_GAP = 4;
const EDGE_GAP = 8;

/** Trả về tọa độ fixed và chiều cao tối đa cho danh sách menu. */
export function placeMenu({
  trigger,
  menu,
  viewport,
  align = "left",
}: {
  trigger: TriggerRect;
  menu: MenuSize;
  viewport: ViewportSize;
  align?: "left" | "right";
}): MenuPosition {
  const preferredLeft = align === "right" ? trigger.right - menu.width : trigger.left;
  const maxLeft = viewport.width - EDGE_GAP - menu.width;
  const left = Math.max(EDGE_GAP, Math.min(preferredLeft, maxLeft));

  const spaceBelow = Math.max(0, viewport.height - trigger.bottom - TRIGGER_GAP - EDGE_GAP);
  const spaceAbove = Math.max(0, trigger.top - TRIGGER_GAP - EDGE_GAP);

  if (spaceBelow >= menu.height || spaceBelow >= spaceAbove) {
    return {
      left,
      top: trigger.bottom + TRIGGER_GAP,
      maxHeight: spaceBelow,
    };
  }

  const renderedHeight = Math.min(menu.height, spaceAbove);
  return {
    left,
    top: trigger.top - TRIGGER_GAP - renderedHeight,
    maxHeight: spaceAbove,
  };
}
