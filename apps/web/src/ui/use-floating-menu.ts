"use client";

/** Hook dùng chung cho khung nổi dạng menu: định vị bằng placeMenu, đưa con trỏ vào và tự đóng khi rời. */
import { useCallback, useEffect, useId, useLayoutEffect, useRef, useState } from "react";
import { placeMenu } from "./menu-position";

const DEFAULT_ITEM_SELECTOR = '[role="menuitem"], [role="menuitemradio"]';

export interface UseFloatingMenuOptions {
  align?: "left" | "right";
  /** Đổi khi số mục hoặc nội dung đổi để đặt lại vị trí khung nổi. */
  layoutKey?: unknown;
  itemSelector?: string;
}

export function useFloatingMenu({
  align = "left",
  layoutKey,
  itemSelector = DEFAULT_ITEM_SELECTOR,
}: UseFloatingMenuOptions = {}) {
  const [open, setOpen] = useState(false);
  const rootRef = useRef<HTMLDivElement | null>(null);
  const triggerRef = useRef<HTMLButtonElement | null>(null);
  const menuRef = useRef<HTMLDivElement | null>(null);
  const menuId = useId();

  const getItems = useCallback(
    () => Array.from(menuRef.current?.querySelectorAll<HTMLButtonElement>(itemSelector) ?? []),
    [itemSelector]
  );

  const close = useCallback(() => {
    setOpen(false);
    triggerRef.current?.focus();
  }, []);

  // Đặt vị trí fixed theo trigger và viewport để không bị cột có overflow cắt mất.
  useLayoutEffect(() => {
    const trigger = triggerRef.current;
    const menu = menuRef.current;
    if (!open || !trigger || !menu) return;
    menu.style.maxHeight = "";
    const pos = placeMenu({
      trigger: trigger.getBoundingClientRect(),
      menu: menu.getBoundingClientRect(),
      viewport: {
        width: document.documentElement.clientWidth,
        height: document.documentElement.clientHeight,
      },
      align,
    });
    menu.style.left = `${pos.left}px`;
    menu.style.top = `${pos.top}px`;
    menu.style.maxHeight = `${pos.maxHeight}px`;
  }, [open, align, layoutKey]);

  useEffect(() => {
    if (!open) return;
    const menu = menuRef.current;
    const chosen = menu?.querySelector<HTMLButtonElement>('[aria-checked="true"]');
    (chosen ?? menu?.querySelector<HTMLButtonElement>(itemSelector))?.focus();

    const onPointerDown = (event: PointerEvent) => {
      const target = event.target as Node;
      if (!rootRef.current?.contains(target) && !menuRef.current?.contains(target)) {
        setOpen(false);
      }
    };
    const onScroll = (event: Event) => {
      const target = event.target;
      if (menuRef.current && target instanceof Node && menuRef.current.contains(target)) {
        return;
      }
      setOpen(false);
    };
    const onResize = () => setOpen(false);

    document.addEventListener("pointerdown", onPointerDown);
    window.addEventListener("scroll", onScroll, true);
    window.addEventListener("resize", onResize);
    return () => {
      document.removeEventListener("pointerdown", onPointerDown);
      window.removeEventListener("scroll", onScroll, true);
      window.removeEventListener("resize", onResize);
    };
  }, [open, itemSelector]);

  const handleDismissKey = useCallback(
    (event: React.KeyboardEvent): boolean => {
      if (event.key === "Escape") {
        event.stopPropagation();
        close();
        return true;
      }
      if (event.key === "Tab") {
        // Danh sách nằm cuối trang, về lại nút để Tab đi tiếp đúng chỗ.
        close();
        return true;
      }
      return false;
    },
    [close]
  );

  return {
    open,
    setOpen,
    close,
    rootRef,
    triggerRef,
    menuRef,
    menuId,
    getItems,
    handleDismissKey,
  };
}
