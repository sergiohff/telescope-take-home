-- Signals:   T3_young_churn
-- Question:  How fast do young vendors in the top 30 markets lose employees (Revelio, last 12 months)?
-- Method:    Young vendors (output/signals/company_vendors.csv) of the top 30 scored markets -> Revelio RCID via
--            COMPANY_REF.URL = vendor domain (primary-domain row, largest COUNT if several). Churn = whole-company row
--            (CATEGORY_TYPE 'full company', CATEGORY 'NA') of CHURN_1Y. Per market: median over mapped vendors; null if < MIN_N.
-- Assumes:   Vendor domain equals Revelio URL (bare host); CHURN_1Y is the share of employees leaving in the 12 months
--            to the 202609 snapshot; vendors with null CHURN_1Y are dropped from n_basis.
-- Rejected:  LINKEDIN_URL fallback: company_vendors has no LinkedIn URL, and name matching is not guard-safe/exact.
-- Vendor list is generated from company_vendors.csv for the top 30 markets by rank (the guard needs explicit lists).
WITH vendor_domains AS (
  SELECT market_id, domain FROM (VALUES
    (1005856, 'abacus.ai'), (1005856, 'bland.ai'), (1005856, 'bot.space'), (1005856, 'decagon.ai'), (1005856, 'docket.io'),
    (1005856, 'galaxies.com.br'), (1005856, 'gradient-labs.ai'), (1005856, 'inflection.ai'), (1005856, 'langdock.com'), (1005856, 'learnwise.ai'),
    (1005856, 'letter.ai'), (1005856, 'mavenagi.com'), (1005856, 'moonshot.ai'), (1005856, 'parallel.ai'), (1005856, 'regal.ai'),
    (1005856, 'salesmessage.com'), (1005856, 'usefini.com'), (1005856, 'verifast.ai'), (1005856, 'wotnot.io'), (1005856, 'you.com'),
    (1005889, 'ampcode.com'), (1005889, 'codemate.ai'), (1005889, 'cursor.com'), (1005889, 'genspark.ai'), (1005889, 'getunblocked.com'),
    (1005889, 'moonshot.ai'), (1005889, 'oboe.fyi'), (1005889, 'trae.ai'), (1005889, 'zencoder.ai'), (1009064, 'alexi.com'),
    (1009064, 'casestatus.com'), (1009064, 'chamelio.ai'), (1009064, 'clearbrief.com'), (1009064, 'eve.legal'), (1009064, 'evenuplaw.com'),
    (1009064, 'gc.ai'), (1009064, 'genieai.co'), (1009064, 'getcasus.com'), (1009064, 'haast.io'), (1009064, 'intaker.com'),
    (1009064, 'ivo.ai'), (1009064, 'legalfly.com'), (1009064, 'legalontech.com'), (1009064, 'legora.com'), (1009064, 'marytechnology.com'),
    (1009064, 'spellbook.legal'), (1009064, 'supio.com'), (1009064, 'vidur.in'), (1009064, 'wordsmith.ai'), (1009692, 'arcee.ai'),
    (1009692, 'arize.com'), (1009692, 'cast.ai'), (1009692, 'chalk.ai'), (1009692, 'comet.com'), (1009692, 'composio.dev'),
    (1009692, 'dify.ai'), (1009692, 'docs.langchain.com'), (1009692, 'exa.ai'), (1009692, 'langdock.com'), (1009692, 'neysa.ai'),
    (1009692, 'nousresearch.com'), (1009692, 'ollama.ai'), (1009692, 'openrouter.ai'), (1009692, 'orq.ai'), (1009692, 'patronus.ai'),
    (1009692, 'superannotate.com'), (1009692, 'together.ai'), (1009692, 'truefoundry.com'), (1009692, 'versori.com'), (1010585, 'airops.com'),
    (1010585, 'athenahq.ai'), (1010585, 'azoma.ai'), (1010585, 'brandlight.ai'), (1010585, 'chosenly.com'), (1010585, 'genezio.com'),
    (1010585, 'getcito.com'), (1010585, 'gracker.ai'), (1010585, 'gumshoe.ai'), (1010585, 'higoodie.com'), (1010585, 'igeo.ai'),
    (1010585, 'otterly.ai'), (1010585, 'peec.ai'), (1010585, 'pepper.inc'), (1010585, 'scalenut.com'), (1010585, 'searchable.com'),
    (1010585, 'slatehq.com'), (1010585, 'tryprofound.com'), (1010585, 'withdaydream.com'), (1010585, 'writesonic.com'), (1010786, 'ampcode.com'),
    (1010786, 'augmentcode.com'), (1010786, 'codemate.ai'), (1010786, 'coderabbit.ai'), (1010786, 'codium.ai'), (1010786, 'cursor.com'),
    (1010786, 'dataflint.io'), (1010786, 'factory.ai'), (1010786, 'greptile.com'), (1010786, 'kilo.ai'), (1010786, 'ninjatech.ai'),
    (1010786, 'openhands.dev'), (1010786, 'zed.dev'), (1010786, 'zencoder.ai'), (1011149, 'arize.com'), (1011149, 'comet.com'),
    (1011149, 'docs.langchain.com'), (1011149, 'promptlayer.com'), (1011182, 'anyscale.com'), (1011182, 'beacon.li'), (1011182, 'composio.dev'),
    (1011182, 'cortex.io'), (1011182, 'coworker.ai'), (1011182, 'crewai.io'), (1011182, 'diaflow.io'), (1011182, 'docs.langchain.com'),
    (1011182, 'kubeflow.org'), (1011182, 'linear.app'), (1011182, 'lyzr.ai'), (1011182, 'magureinc.com'), (1011182, 'nected.ai'),
    (1011182, 'nexos.ai'), (1011182, 'pokee.ai'), (1011182, 'port.io'), (1011182, 'run.ai'), (1011182, 'starbridge.ai'),
    (1011182, 'tapistro.com'), (1011182, 'union.ai'), (1011644, 'alex.com'), (1011644, 'ashbyhq.com'), (1011644, 'brighthire.com'),
    (1011644, 'candidate.fyi'), (1011644, 'classet.ai'), (1011644, 'easyhireai.com'), (1011644, 'eximius.ai'), (1011644, 'heymilo.ai'),
    (1011644, 'hirequotient.com'), (1011644, 'humanly.io'), (1011644, 'jobtwine.com'), (1011644, 'juicebox.ai'), (1011644, 'klizos.com'),
    (1011644, 'mainder.ai'), (1011644, 'obra.co'), (1011644, 'senseloaf.ai'), (1011644, 'skillbrew.ai'), (1011644, 'tenzo.ai'),
    (1011644, 'workmotion.com'), (1011644, 'zappyhire.com'), (1012436, 'airia.com'), (1012436, 'appsentinels.ai'), (1012436, 'arcjet.com'),
    (1012436, 'calypsoai.com'), (1012436, 'harmonic.security'), (1012436, 'hunto.ai'), (1012436, 'idox.ai'), (1012436, 'kitecyber.com'),
    (1012436, 'langprotect.com'), (1012436, 'neo.ai'), (1012436, 'nightfall.ai'), (1012436, 'obsidiansecurity.com'), (1012436, 'orca.security'),
    (1012436, 'ox.security'), (1012436, 'patronus.ai'), (1012436, 'relyance.ai'), (1012436, 'sweet.security'), (1012568, 'aikido.dev'),
    (1012568, 'arnica.io'), (1012568, 'codeant.ai'), (1012568, 'dryrun.security'), (1012568, 'ox.security'), (1012568, 'semgrep.dev'),
    (1012865, 'coefficient.io'), (1012865, 'getsynopsis.ai'), (1012865, 'hex.tech'), (1012865, 'trackingplan.com'), (1012865, 'unsupervised.com'),
    (1012865, 'uptimeai.com'), (1013461, '1mind.com'), (1013461, 'conduit.ai'), (1013461, 'decagon.ai'), (1013461, 'graia.ai'),
    (1013461, 'infinitewatch.ai'), (1013461, 'laivly.com'), (1013461, 'oliv.ai'), (1013461, 'rapidflare.ai'), (1013461, 'runbear.io'),
    (1013461, 'voiceflow.com'), (1013461, 'writer.com'), (1013461, 'zenzap.co'), (1014089, '1up.ai'), (1014089, 'arphie.ai'),
    (1014089, 'autogenai.com'), (1014089, 'autorfp.ai'), (1014089, 'aviaralabs.com'), (1014089, 'contravault.com'), (1014089, 'conveyor.com'),
    (1014089, 'eaglobal.ai'), (1014089, 'heyiris.ai'), (1014089, 'inventive.ai'), (1014089, 'orbitshift.ai'), (1014089, 'rapidflare.ai'),
    (1014089, 'rohirrim.ai'), (1014089, 'sequesto.com'), (1014089, 'sifthub.io'), (1014089, 'steerlab.ai'), (1014089, 'tribble.ai'),
    (1014089, 'withrealm.com'), (1014122, 'actioneer.com'), (1014122, 'coworker.ai'), (1014122, 'moonshot.ai'), (1014122, 'rapidflare.ai'),
    (1014122, 'trooprlabs.com'), (1080, 'alphamountain.ai'), (1080, 'bfore.ai'), (1080, 'bolster.ai'), (1080, 'brandefense.io'),
    (1080, 'criminalip.io'), (1080, 'crowdsec.net'), (1080, 'cyberxtron.com'), (1080, 'cyble.com'), (1080, 'cyfirma.com'),
    (1080, 'defendify.com'), (1080, 'filigran.io'), (1080, 'hunto.ai'), (1080, 'malanta.ai'), (1080, 'riskprofiler.io'),
    (1080, 'seerist.com'), (1080, 'silentbreach.com'), (1080, 'socradar.io'), (1080, 'styxintel.com'), (1080, 'threatmon.io'),
    (1082, 'blumira.com'), (1082, 'cybaverse.co.uk'), (1082, 'cylerian.com'), (1082, 'exaforce.com'), (1082, 'eye.security'),
    (1082, 'filigran.io'), (1082, 'levelblue.com'), (1082, 'orna.app'), (1082, 'radiantsecurity.ai'), (1082, 'runreveal.com'),
    (1082, 'tines.com'), (1082, 'torq.io'), (1200, 'benjipays.com'), (1200, 'complyance.io'), (1200, 'dddinvoices.com'),
    (1200, 'digits.com'), (1200, 'dualentry.com'), (1200, 'en.getmoss.com'), (1200, 'factura.ai'), (1200, 'getpliant.com'),
    (1200, 'getpluto.com'), (1200, 'payflows.io'), (1200, 'payhawk.com'), (1200, 'pemo.io'), (1200, 'pivotapp.ai'),
    (1200, 'predictap.com'), (1200, 'procuredesk.com'), (1200, 'prokraya.com'), (1200, 'sayanchor.com'), (1200, 'sequencehq.com'),
    (1200, 'tidely.com'), (1200, 'trailhq.com'), (1545, 'chargezoom.com'), (1545, 'checkoutchamp.com'), (1545, 'continuoustech.com'),
    (1545, 'dodopayments.com'), (1545, 'dualentry.com'), (1545, 'getflexpoint.com'), (1545, 'hyperline.co'), (1545, 'kinde.com'),
    (1545, 'moesif.com'), (1545, 'monetize360.com'), (1545, 'nue.io'), (1545, 'ordwaylabs.com'), (1545, 'pabbly.com'),
    (1545, 'plock.io'), (1545, 'ratiotech.com'), (1545, 'sequencehq.com'), (1545, 'subscript.com'), (1545, 'tabs.inc'),
    (1545, 'younium.com'), (1545, 'zenskar.com'), (1580, '1up.ai'), (1580, 'autorfp.ai'), (1580, 'aviaralabs.com'),
    (1580, 'beaconbid.com'), (1580, 'contravault.com'), (1580, 'conveyor.com'), (1580, 'dualentry.com'), (1580, 'eaglobal.ai'),
    (1580, 'eunasolutions.com'), (1580, 'fairmarkit.com'), (1580, 'heyiris.ai'), (1580, 'inventive.ai'), (1580, 'oboloo.com'),
    (1580, 'olive.app'), (1580, 'omnea.co'), (1580, 'orbitshift.ai'), (1580, 'sequesto.com'), (1580, 'sifthub.io'),
    (1580, 'tribble.ai'), (1580, 'withrealm.com'), (1652, 'bluepond.ai'), (1652, 'ennabl.com'), (1652, 'wynenterprise.com'),
    (179, 'attio.com'), (179, 'bevatel.com'), (179, 'checkoutchamp.com'), (179, 'coffee.ai'), (179, 'crmtravel.in'),
    (179, 'figstack.com'), (179, 'furious-squad.com'), (179, 'instantly.ai'), (179, 'keychain.com'), (179, 'kylas.io'),
    (179, 'kyriossystems.com'), (179, 'lightfield.app'), (179, 'oliv.ai'), (179, 'reevo.ai'), (179, 'salescaptain.com'),
    (179, 'salestarget.ai'), (179, 'sembark.com'), (179, 'superleap.com'), (179, 'theinfinityhub.com'), (179, 'usedalil.ai'),
    (1797, 'blumira.com'), (1797, 'blusapphire.com'), (1797, 'cloudarmor.in'), (1797, 'cybaverse.co.uk'), (1797, 'defendify.com'),
    (1797, 'exaforce.com'), (1797, 'eye.security'), (1797, 'gradientcyber.com'), (1797, 'guardz.com'), (1797, 'levelblue.com'),
    (1797, 'threatdown.com'), (2387, 'apheris.com'), (2387, 'bobsled.co'), (2387, 'deck.co'), (2387, 'explorium.ai'),
    (2387, 'flatfile.io'), (2387, 'peliqan.io'), (2387, 'popsink.com'), (2387, 'zengines.ai'), (2437, '1mind.com'),
    (2437, 'bland.ai'), (2437, 'chatbase.co'), (2437, 'cognition.ai'), (2437, 'composio.dev'), (2437, 'cresta.com'),
    (2437, 'docket.io'), (2437, 'dust.tt'), (2437, 'entrans.ai'), (2437, 'giga.ai'), (2437, 'juicebox.ai'),
    (2437, 'langdock.com'), (2437, 'linear.app'), (2437, 'lyzr.ai'), (2437, 'manus.im'), (2437, 'maqsam.com'),
    (2437, 'puzzel.com'), (2437, 'regal.ai'), (2437, 'ringg.ai'), (2437, 'viktor.com'), (257, 'adaptive.live'),
    (257, 'cloudeagle.ai'), (257, 'corma.io'), (257, 'descope.com'), (257, 'entrans.ai'), (257, 'frontegg.com'),
    (257, 'getcakewalk.io'), (257, 'getprimo.com'), (257, 'josys.com'), (257, 'linx.security'), (257, 'observeid.com'),
    (257, 'p0.dev'), (257, 'pomerium.com'), (257, 'toriihq.com'), (257, 'torq.io'), (257, 'withwillow.ai'),
    (257, 'zitadel.com'), (257, 'zluri.com'), (2873, 'asanify.ai'), (2873, 'cercli.com'), (2873, 'easystaff.io'),
    (2873, 'everee.com'), (2873, 'getclair.com'), (2873, 'gloroots.com'), (2873, 'hireborderless.com'), (2873, 'lano.io'),
    (2873, 'nativeteams.com'), (2873, 'nickel.com'), (2873, 'oysterhr.com'), (2873, 'pioinc.com'), (2873, 'remofirst.com'),
    (2873, 'remotepass.com'), (2873, 'riseworks.io'), (2873, 'talentdesk.io'), (2873, 'talentir.com'), (2873, 'usedots.com'),
    (2873, 'wingspan.app'), (2873, 'wisemonk.io'), (411, 'bytebase.com'), (411, 'dqlabs.ai'), (411, 'fireflai.ai'),
    (411, 'peliqan.io'), (411, 'siffletdata.com'), (411, 'sparetech.io'), (563, 'codeant.ai'), (563, 'coderabbit.ai'),
    (563, 'greptile.com'), (563, 'linear.app'), (90, 'billergenie.com'), (90, 'digits.com'), (90, 'finom.co'),
    (90, 'hisabkitab.co'), (90, 'hyperline.co'), (90, 'light.inc'), (90, 'mezan.sa'), (90, 'monetizenow.io'),
    (90, 'muralpay.com'), (90, 'nue.io'), (90, 'ordwaylabs.com'), (90, 'pabbly.com'), (90, 'profitsolv.com'),
    (90, 'refrens.com'), (90, 'resolvepay.com'), (90, 'sayanchor.com'), (90, 'sequencehq.com'), (90, 'tabs.inc'),
    (90, 'webpros.com'), (90, 'zenskar.com')
  ) AS t(market_id, domain)
),
mapped AS (
  SELECT URL AS domain,
         RCID AS rcid,
         ROW_NUMBER() OVER (PARTITION BY URL
                            ORDER BY IS_DOMAIN_PRIMARY DESC NULLS LAST, COUNT DESC NULLS LAST, RCID) AS pick
  FROM ARCHIVE_REVELIO.TELESCOPE.COMPANY_REF_202609
  WHERE URL IN (
    '1mind.com', '1up.ai', 'abacus.ai', 'actioneer.com', 'adaptive.live', 'aikido.dev', 'airia.com', 'airops.com',
    'alex.com', 'alexi.com', 'alphamountain.ai', 'ampcode.com', 'anyscale.com', 'apheris.com', 'appsentinels.ai', 'arcee.ai',
    'arcjet.com', 'arize.com', 'arnica.io', 'arphie.ai', 'asanify.ai', 'ashbyhq.com', 'athenahq.ai', 'attio.com',
    'augmentcode.com', 'autogenai.com', 'autorfp.ai', 'aviaralabs.com', 'azoma.ai', 'beacon.li', 'beaconbid.com', 'benjipays.com',
    'bevatel.com', 'bfore.ai', 'billergenie.com', 'bland.ai', 'bluepond.ai', 'blumira.com', 'blusapphire.com', 'bobsled.co',
    'bolster.ai', 'bot.space', 'brandefense.io', 'brandlight.ai', 'brighthire.com', 'bytebase.com', 'calypsoai.com', 'candidate.fyi',
    'casestatus.com', 'cast.ai', 'cercli.com', 'chalk.ai', 'chamelio.ai', 'chargezoom.com', 'chatbase.co', 'checkoutchamp.com',
    'chosenly.com', 'classet.ai', 'clearbrief.com', 'cloudarmor.in', 'cloudeagle.ai', 'codeant.ai', 'codemate.ai', 'coderabbit.ai',
    'codium.ai', 'coefficient.io', 'coffee.ai', 'cognition.ai', 'comet.com', 'complyance.io', 'composio.dev', 'conduit.ai',
    'continuoustech.com', 'contravault.com', 'conveyor.com', 'corma.io', 'cortex.io', 'coworker.ai', 'cresta.com', 'crewai.io',
    'criminalip.io', 'crmtravel.in', 'crowdsec.net', 'cursor.com', 'cybaverse.co.uk', 'cyberxtron.com', 'cyble.com', 'cyfirma.com',
    'cylerian.com', 'dataflint.io', 'dddinvoices.com', 'decagon.ai', 'deck.co', 'defendify.com', 'descope.com', 'diaflow.io',
    'dify.ai', 'digits.com', 'docket.io', 'docs.langchain.com', 'dodopayments.com', 'dqlabs.ai', 'dryrun.security', 'dualentry.com',
    'dust.tt', 'eaglobal.ai', 'easyhireai.com', 'easystaff.io', 'en.getmoss.com', 'ennabl.com', 'entrans.ai', 'eunasolutions.com',
    'eve.legal', 'evenuplaw.com', 'everee.com', 'exa.ai', 'exaforce.com', 'eximius.ai', 'explorium.ai', 'eye.security',
    'factory.ai', 'factura.ai', 'fairmarkit.com', 'figstack.com', 'filigran.io', 'finom.co', 'fireflai.ai', 'flatfile.io',
    'frontegg.com', 'furious-squad.com', 'galaxies.com.br', 'gc.ai', 'genezio.com', 'genieai.co', 'genspark.ai', 'getcakewalk.io',
    'getcasus.com', 'getcito.com', 'getclair.com', 'getflexpoint.com', 'getpliant.com', 'getpluto.com', 'getprimo.com', 'getsynopsis.ai',
    'getunblocked.com', 'giga.ai', 'gloroots.com', 'gracker.ai', 'gradient-labs.ai', 'gradientcyber.com', 'graia.ai', 'greptile.com',
    'guardz.com', 'gumshoe.ai', 'haast.io', 'harmonic.security', 'hex.tech', 'heyiris.ai', 'heymilo.ai', 'higoodie.com',
    'hireborderless.com', 'hirequotient.com', 'hisabkitab.co', 'humanly.io', 'hunto.ai', 'hyperline.co', 'idox.ai', 'igeo.ai',
    'infinitewatch.ai', 'inflection.ai', 'instantly.ai', 'intaker.com', 'inventive.ai', 'ivo.ai', 'jobtwine.com', 'josys.com',
    'juicebox.ai', 'keychain.com', 'kilo.ai', 'kinde.com', 'kitecyber.com', 'klizos.com', 'kubeflow.org', 'kylas.io',
    'kyriossystems.com', 'laivly.com', 'langdock.com', 'langprotect.com', 'lano.io', 'learnwise.ai', 'legalfly.com', 'legalontech.com',
    'legora.com', 'letter.ai', 'levelblue.com', 'light.inc', 'lightfield.app', 'linear.app', 'linx.security', 'lyzr.ai',
    'magureinc.com', 'mainder.ai', 'malanta.ai', 'manus.im', 'maqsam.com', 'marytechnology.com', 'mavenagi.com', 'mezan.sa',
    'moesif.com', 'monetize360.com', 'monetizenow.io', 'moonshot.ai', 'muralpay.com', 'nativeteams.com', 'nected.ai', 'neo.ai',
    'nexos.ai', 'neysa.ai', 'nickel.com', 'nightfall.ai', 'ninjatech.ai', 'nousresearch.com', 'nue.io', 'oboe.fyi',
    'oboloo.com', 'obra.co', 'observeid.com', 'obsidiansecurity.com', 'oliv.ai', 'olive.app', 'ollama.ai', 'omnea.co',
    'openhands.dev', 'openrouter.ai', 'orbitshift.ai', 'orca.security', 'ordwaylabs.com', 'orna.app', 'orq.ai', 'otterly.ai',
    'ox.security', 'oysterhr.com', 'p0.dev', 'pabbly.com', 'parallel.ai', 'patronus.ai', 'payflows.io', 'payhawk.com',
    'peec.ai', 'peliqan.io', 'pemo.io', 'pepper.inc', 'pioinc.com', 'pivotapp.ai', 'plock.io', 'pokee.ai',
    'pomerium.com', 'popsink.com', 'port.io', 'predictap.com', 'procuredesk.com', 'profitsolv.com', 'prokraya.com', 'promptlayer.com',
    'puzzel.com', 'radiantsecurity.ai', 'rapidflare.ai', 'ratiotech.com', 'reevo.ai', 'refrens.com', 'regal.ai', 'relyance.ai',
    'remofirst.com', 'remotepass.com', 'resolvepay.com', 'ringg.ai', 'riseworks.io', 'riskprofiler.io', 'rohirrim.ai', 'run.ai',
    'runbear.io', 'runreveal.com', 'salescaptain.com', 'salesmessage.com', 'salestarget.ai', 'sayanchor.com', 'scalenut.com', 'searchable.com',
    'seerist.com', 'sembark.com', 'semgrep.dev', 'senseloaf.ai', 'sequencehq.com', 'sequesto.com', 'siffletdata.com', 'sifthub.io',
    'silentbreach.com', 'skillbrew.ai', 'slatehq.com', 'socradar.io', 'sparetech.io', 'spellbook.legal', 'starbridge.ai', 'steerlab.ai',
    'styxintel.com', 'subscript.com', 'superannotate.com', 'superleap.com', 'supio.com', 'sweet.security', 'tabs.inc', 'talentdesk.io',
    'talentir.com', 'tapistro.com', 'tenzo.ai', 'theinfinityhub.com', 'threatdown.com', 'threatmon.io', 'tidely.com', 'tines.com',
    'together.ai', 'toriihq.com', 'torq.io', 'trackingplan.com', 'trae.ai', 'trailhq.com', 'tribble.ai', 'trooprlabs.com',
    'truefoundry.com', 'tryprofound.com', 'union.ai', 'unsupervised.com', 'uptimeai.com', 'usedalil.ai', 'usedots.com', 'usefini.com',
    'verifast.ai', 'versori.com', 'vidur.in', 'viktor.com', 'voiceflow.com', 'webpros.com', 'wingspan.app', 'wisemonk.io',
    'withdaydream.com', 'withrealm.com', 'withwillow.ai', 'wordsmith.ai', 'workmotion.com', 'wotnot.io', 'writer.com', 'writesonic.com',
    'wynenterprise.com', 'you.com', 'younium.com', 'zappyhire.com', 'zed.dev', 'zencoder.ai', 'zengines.ai', 'zenskar.com',
    'zenzap.co', 'zitadel.com', 'zluri.com'
  )
),
vendor_rcid AS (
  SELECT vd.market_id, vd.domain, m.rcid
  FROM vendor_domains vd
  LEFT JOIN mapped m ON m.domain = vd.domain AND m.pick = 1
),
churn AS (
  SELECT RCID AS rcid, CHURN_1Y AS churn_1y
  FROM ARCHIVE_REVELIO.TELESCOPE.GROWTH_METRICS_202609
  WHERE RCID IN (SELECT rcid FROM mapped WHERE pick = 1)
    AND CATEGORY_TYPE = 'full company'
),
per_market AS (
  SELECT vr.market_id,
         COUNT(*) AS n_vendors,
         COUNT(vr.rcid) AS n_mapped,
         COUNT(c.churn_1y) AS n_churn,
         MEDIAN(c.churn_1y) AS median_churn
  FROM vendor_rcid vr
  LEFT JOIN churn c ON c.rcid = vr.rcid
  GROUP BY vr.market_id
)
SELECT market_id::varchar AS market_id,
       'T3_young_churn' AS signal_id,
       CASE WHEN n_churn >= 5 THEN median_churn END AS value,
       n_churn AS n_basis,
       n_mapped || ' of ' || n_vendors || ' young vendors mapped to a Revelio RCID, ' || n_churn
         || ' with CHURN_1Y' || CASE WHEN n_churn < 5 THEN '; n_basis < min_n' ELSE '' END AS note
FROM per_market
ORDER BY market_id
