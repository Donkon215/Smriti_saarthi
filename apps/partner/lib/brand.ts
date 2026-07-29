/**
 * Centralized brand configuration for Smriti Saarthi Partner Portal
 * 
 * This module provides consistent branding across the partner portal.
 * Internal/legacy identifiers (vidyai://, vida_live_*, etc.) remain unchanged for compatibility.
 */

export const BRAND = {
  publicName: "Smriti Saarthi",
  shortName: "Smriti Saarthi",
  tagline: "Nothing Forgotten. Everything Mastered.",
  legacyInternalName: "VidyAI",
  supportEmail: process.env.NEXT_PUBLIC_SUPPORT_EMAIL ?? "support@vidyai.in",
  domain: "vidyai.in", // Preserved until DNS migration
  apiName: "Smriti Saarthi API",
} as const;

export type Brand = typeof BRAND;
