/**
 * Centralized CyberShield profile configuration (Personal Portfolio Edition).
 * Displays Praahna V under Design & Development.
 */

export type TeamShowcaseVariant = 'team' | 'personal';

export interface MainProfile {
  name: string;
  monogram: string;
  roleKey: string;
  departmentKey: string;
  githubUrl: string;
  linkedinUrl: string;
}

export interface SupportingMember {
  id: string;
  name: string;
  monogram: string;
  roleKey: string;
  departmentKey: string;
  accent: 'purple' | 'emerald' | 'cyan';
  visual: 'particles' | 'network' | 'circuit';
  codeLabel: string;
}

const DEFAULT_VARIANT: TeamShowcaseVariant = 'personal';

const envVariant = (import.meta.env.VITE_TEAM_VARIANT as string | undefined)?.trim().toLowerCase();

export const TEAM_SHOWCASE_VARIANT: TeamShowcaseVariant =
  envVariant === 'personal' || envVariant === 'team' ? envVariant : DEFAULT_VARIANT;

export const MAIN_PROFILE: MainProfile = {
  name: 'Praahna V',
  monogram: 'PV',
  roleKey: 'team.roles.designDev',
  departmentKey: 'team.departments.full',
  githubUrl: 'https://github.com/praahna',
  linkedinUrl: 'https://www.linkedin.com/in/v-praahna-505212444/',
};

export const SUPPORTING_MEMBERS: SupportingMember[] = [];
