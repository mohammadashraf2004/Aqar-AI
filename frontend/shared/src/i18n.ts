/** Minimal shared string catalog. Apps may extend with their own namespaces. */
export const en: Dictionary = {
  common: {
    retry: "Try again",
    save: "Save",
    saved: "Saved",
    cancel: "Cancel",
    somethingWrong: "Something went wrong. Please try again.",
    checkConnection: "Check your connection and try again.",
    noAccess: "You don't have access to this.",
    loading: "Loading…",
  },
  availability: {
    available: "Available",
    needsConfirmation: "Availability needs confirmation",
    reserved: "Reserved",
    sold: "Sold",
  },
  chat: {
    placeholder: "Tell me what you're looking for…",
    talkToAI: "Talk to AI",
    aiTyping: "AI is thinking…",
    emptyTitle: "Ask me anything about properties",
    emptySubtitle: "Budget, area, bedrooms, payment plan, 3D — I'll find the best options.",
  },
  property: {
    match: "Match",
    downPayment: "Down payment",
    monthly: "Monthly",
    delivery: "Delivery",
    explore3d: "Explore 3D",
    floorPlan: "View Floor Plan",
    virtualTour: "Virtual Tour",
    requestViewing: "Request Viewing",
    compare: "Compare",
    unavailable3d: "3D visualization unavailable",
  },
  viewing: {
    sent: "Your viewing request has been sent.",
    title: "Request a viewing",
  },
  empty: {
    saved: "You haven't saved any properties yet.",
    leads: "No leads yet.",
    documents: "No documents uploaded.",
    threeD: "No 3D models uploaded.",
    results: "I couldn't find an exact match — here are some close options.",
  },
} as const;

export const ar: Dictionary = {
  common: {
    retry: "حاول تاني",
    save: "حفظ",
    saved: "اتحفظ",
    cancel: "إلغاء",
    somethingWrong: "حصل خطأ. حاول تاني.",
    checkConnection: "اتأكد من الاتصال وحاول تاني.",
    noAccess: "مالكش صلاحية للوصول لده.",
    loading: "جاري التحميل…",
  },
  availability: {
    available: "متاح",
    needsConfirmation: "التوفر محتاج تأكيد",
    reserved: "محجوز",
    sold: "مباع",
  },
  chat: {
    placeholder: "قولي بتدور على إيه…",
    talkToAI: "اتكلم مع الـ AI",
    aiTyping: "الـ AI بيفكر…",
    emptyTitle: "اسألني أي حاجة عن العقارات",
    emptySubtitle: "الميزانية، المنطقة، الأوض، خطة السداد، الـ 3D — هجيبلك أفضل الخيارات.",
  },
  property: {
    match: "توافق",
    downPayment: "المقدم",
    monthly: "القسط الشهري",
    delivery: "التسليم",
    explore3d: "شوف الـ 3D",
    floorPlan: "شوف المخطط",
    virtualTour: "جولة افتراضية",
    requestViewing: "اطلب معاينة",
    compare: "قارن",
    unavailable3d: "الـ 3D غير متاح",
  },
  viewing: {
    sent: "تم إرسال طلب المعاينة.",
    title: "اطلب معاينة",
  },
  empty: {
    saved: "لسه ماحفظتش أي عقارات.",
    leads: "لا يوجد leads.",
    documents: "لا توجد مستندات.",
    threeD: "لا توجد نماذج 3D.",
    results: "مالقيتش تطابق كامل — دي خيارات قريبة.",
  },
} as const;

export interface Dictionary {
  common: Record<
    "retry" | "save" | "saved" | "cancel" | "somethingWrong" | "checkConnection" | "noAccess" | "loading",
    string
  >;
  availability: Record<"available" | "needsConfirmation" | "reserved" | "sold", string>;
  chat: Record<"placeholder" | "talkToAI" | "aiTyping" | "emptyTitle" | "emptySubtitle", string>;
  property: Record<
    | "match" | "downPayment" | "monthly" | "delivery" | "explore3d" | "floorPlan"
    | "virtualTour" | "requestViewing" | "compare" | "unavailable3d",
    string
  >;
  viewing: Record<"sent" | "title", string>;
  empty: Record<"saved" | "leads" | "documents" | "threeD" | "results", string>;
}

export const dictionaries: Record<"en" | "ar", Dictionary> = { en, ar };
export type LocaleKey = keyof typeof dictionaries;
export function isRtl(locale: string): boolean {
  return locale.toLowerCase().startsWith("ar");
}
