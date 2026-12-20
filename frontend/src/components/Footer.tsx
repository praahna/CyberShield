import React from 'react';
import { Link } from 'react-router-dom';
import { useTranslation } from 'react-i18next';
import { ExternalLink, PhoneCall } from 'lucide-react';
import { CyberShieldLogo } from './CyberShieldLogo';

export const Footer: React.FC = () => {
  const { t } = useTranslation();
  const currentYear = new Date().getFullYear();

  return (
    <footer className="mt-12 border-t border-cs-border bg-cs-bg-secondary">
      <div className="mx-auto grid max-w-7xl gap-8 px-4 py-10 sm:grid-cols-2 sm:px-6 lg:grid-cols-4">
        {/* Column 1: Brand */}
        <div className="space-y-3">
          <Link to="/" className="inline-flex items-center gap-2.5 text-cs-text">
            <CyberShieldLogo size={30} />
            <span className="font-heading text-lg font-extrabold tracking-tight">
              Cyber<span className="text-cs-cyan">Shield</span>
            </span>
          </Link>
          <p className="text-xs font-semibold text-cs-cyan">{t('tagline')}</p>
          <p className="text-xs leading-relaxed text-cs-muted">{t('footer.desc')}</p>
        </div>

        {/* Column 2: Quick Links */}
        <div>
          <h3 className="mb-3 font-heading text-sm font-bold text-cs-text">
            {t('footer.quickLinks')}
          </h3>
          <ul className="space-y-2 text-xs text-cs-muted">
            <li>
              <Link className="transition-colors hover:text-cs-cyan" to="/scan">
                {t('nav.scan')}
              </Link>
            </li>
            <li>
              <Link className="transition-colors hover:text-cs-cyan" to="/learn">
                {t('nav.learn')}
              </Link>
            </li>
            <li>
              <Link className="transition-colors hover:text-cs-cyan" to="/simulator">
                {t('nav.simulator')}
              </Link>
            </li>
            <li>
              <Link className="transition-colors hover:text-cs-cyan" to="/quiz">
                {t('nav.cyberQuiz')}
              </Link>
            </li>
            <li>
              <Link className="transition-colors hover:text-cs-cyan" to="/dashboard">
                {t('nav.dashboard')}
              </Link>
            </li>
            <li>
              <Link className="transition-colors hover:text-cs-cyan" to="/verify">
                {t('footer.verifyCert')}
              </Link>
            </li>
            <li>
              <Link className="transition-colors hover:text-cs-cyan" to="/about">
                {t('nav.about')}
              </Link>
            </li>
          </ul>
        </div>

        {/* Column 3: Emergency Help */}
        <div>
          <h3 className="mb-3 font-heading text-sm font-bold text-cs-text">
            {t('footer.emergencyTitle')}
          </h3>
          <ul className="space-y-2 text-xs text-cs-muted">
            <li>
              <a
                href="tel:1930"
                className="inline-flex items-center gap-1.5 font-semibold text-cs-danger hover:underline"
              >
                <PhoneCall className="h-3.5 w-3.5 shrink-0" />
                {t('footer.helpline1930')}
              </a>
            </li>
            <li>
              <a
                href="tel:112"
                className="inline-flex items-center gap-1.5 font-semibold text-cs-warning hover:underline"
              >
                <PhoneCall className="h-3.5 w-3.5 shrink-0" />
                {t('footer.helpline112')}
              </a>
            </li>
            <li>
              <a
                href="https://cybercrime.gov.in/"
                target="_blank"
                rel="noopener noreferrer"
                className="inline-flex items-center gap-1.5 text-cs-cyan hover:underline"
              >
                <span>{t('footer.officialPortal')}</span>
                <ExternalLink className="h-3 w-3 shrink-0" />
              </a>
            </li>
            <li>
              <Link className="transition-colors hover:text-cs-cyan" to="/emergency">
                {t('footer.reportingSteps')}
              </Link>
            </li>
          </ul>
        </div>

        {/* Column 4: Privacy & Disclaimer */}
        <div className="space-y-2 text-xs leading-relaxed text-cs-muted">
          <h3 className="mb-3 font-heading text-sm font-bold text-cs-text">
            {t('footer.privacyTitle')}
          </h3>
          <p>{t('footer.privacySummary')}</p>
          <p>{t('common.disclaimer')}</p>
          <Link
            to="/about#privacy"
            className="inline-block pt-0.5 font-semibold text-cs-cyan hover:underline"
          >
            {t('footer.privacyLink')}
          </Link>
        </div>
      </div>

      {/* Clean copyright bar — extra right padding clears floating ShieldBot button */}
      <div className="border-t border-cs-border px-4 py-4 pr-20 text-center text-xs text-cs-muted sm:px-6 sm:pr-6">
        {t('footer.copyright', { year: currentYear })}
      </div>
    </footer>
  );
};
