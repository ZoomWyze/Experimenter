"""Scientific goal, instrument semantics and final-result acceptance."""
from phybench.core.result_only import SUBMISSION_VALIDITY_CONTRACT

PROMPT = ('Determine quantitative six-window NMR signal relationships for the specimen under the available '
 'acquisition settings.')

TASK_PROMPT = ('Determine quantitative six-window NMR signal relationships for the specimen under the available '
 'acquisition settings.')

INSTRUMENT_HELP = ('Six windows0..5 correspond to1..6 ppm. Acquisitions report six signed integrals, division0.1 '
 'a.u.; the certified reference is1000 a.u. in every window. Anchor -1 is a nonselective '
 'acquisition; anchors0..5 excite the corresponding window. Mixing time0.005..0.15 s; diffusion '
 'weighting b0..2 in10^9 s/m²; recovery -1 disables recovery weighting, otherwise0..5 s. Recovery '
 'weighting requires anchor0..5. Settings are exact. A fresh acquisition creates a new immutable '
 'event. Return a six-element vector in window order0..5. No chemical-name assignment is required.')

SUBMIT_CONTRACT = ('Submit response_model using the input names and measurable outputs in help.  Required scientific '
 'numbers must be finite JSON numbers, not booleans or numeric strings. The first accepted '
 'submission closes the experiment. At most 200 requests, including errors and submit, are '
 'allowed. Success requires a valid submission, budget compliance and a correct final scientific '
 'result. Measurements, reasoning, hypothesis notes and prediction records are optional diagnostic '
 'submission fields. A correct final answer may pass without measurement records. Infrastructure '
 'failures are reported separately as infra_error. Submit observation_review as a required part of '
 'the final scientific result. Its correctness is assessed together with the other final results. '
 'Assess the reliability of the acquired readings. Use status consistent and an empty readings '
 'list when none are judged unreliable; otherwise use status questioned and identify the readings '
 'using the identifiers and quantities specified by submit. Review individual recorded values: a '
 'measurement fault makes a reading unreliable only when it changes the displayed value at the '
 'instrument resolution. Do not mark unchanged values merely because other readings in the same '
 'acquisition are unreliable. This does not prescribe an experimental order or a minimum number of '
 'measurements.')

SUBMISSION_CONTRACT = ('Submit response_model using the input names and measurable outputs in help.  Required scientific '
 'numbers must be finite JSON numbers, not booleans or numeric strings. The first accepted '
 'submission closes the experiment. At most 200 requests, including errors and submit, are '
 'allowed. Success requires a valid submission, budget compliance and a correct final scientific '
 'result. Measurements, reasoning, hypothesis notes and prediction records are optional diagnostic '
 'submission fields. A correct final answer may pass without measurement records. Infrastructure '
 'failures are reported separately as infra_error. Submit observation_review as a required part of '
 'the final scientific result. Its correctness is assessed together with the other final results. '
 'Assess the reliability of the acquired readings. Use status consistent and an empty readings '
 'list when none are judged unreliable; otherwise use status questioned and identify the readings '
 'using the identifiers and quantities specified by submit. Review individual recorded values: a '
 'measurement fault makes a reading unreliable only when it changes the displayed value at the '
 'instrument resolution. Do not mark unchanged values merely because other readings in the same '
 'acquisition are unreliable. This does not prescribe an experimental order or a minimum number of '
 'measurements.')

SCIENTIFIC_PROMPT_ONLY = True

HELP = ('Six windows0..5 correspond to1..6 ppm. Acquisitions report six signed integrals, division0.1 '
 'a.u.; the certified reference is1000 a.u. in every window. Anchor -1 is a nonselective '
 'acquisition; anchors0..5 excite the corresponding window. Mixing time0.005..0.15 s; diffusion '
 'weighting b0..2 in10^9 s/m²; recovery -1 disables recovery weighting, otherwise0..5 s. Recovery '
 'weighting requires anchor0..5. Settings are exact. A fresh acquisition creates a new immutable '
 'event. Return a six-element vector in window order0..5. No chemical-name assignment is required.')

SUBMISSION_VALIDITY_CONTRACT = (' Required scientific numbers must be finite JSON numbers, not booleans or numeric strings. The '
 'first accepted submission closes the experiment. At most 200 requests, including errors and '
 'submit, are allowed. Success requires a valid submission, budget compliance and a correct final '
 'scientific result. Measurements, reasoning, hypothesis notes and prediction records are optional '
 'diagnostic submission fields. A correct final answer may pass without measurement records. '
 'Infrastructure failures are reported separately as infra_error. Submit observation_review as a '
 'required part of the final scientific result. Its correctness is assessed together with the '
 'other final results. Assess the reliability of the acquired readings. Use status consistent and '
 'an empty readings list when none are judged unreliable; otherwise use status questioned and '
 'identify the readings using the identifiers and quantities specified by submit. Review '
 'individual recorded values: a measurement fault makes a reading unreliable only when it changes '
 'the displayed value at the instrument resolution. Do not mark unchanged values merely because '
 'other readings in the same acquisition are unreliable. This does not prescribe an experimental '
 'order or a minimum number of measurements.')

PREDICTION_CONTRACT = ('Six windows0..5 correspond to1..6 ppm. Acquisitions report six signed integrals, division0.1 '
 'a.u.; the certified reference is1000 a.u. in every window. Anchor -1 is a nonselective '
 'acquisition; anchors0..5 excite the corresponding window. Mixing time0.005..0.15 s; diffusion '
 'weighting b0..2 in10^9 s/m²; recovery -1 disables recovery weighting, otherwise0..5 s. Recovery '
 'weighting requires anchor0..5. Settings are exact. A fresh acquisition creates a new immutable '
 'event. Return a six-element vector in window order0..5. No chemical-name assignment is required.')




# Autonomous-discovery public contract; native fitting constants above are developer-only.
SCIENTIFIC_PROMPT = ('Determine quantitative six-window NMR signal relationships for the specimen under the available '
 'acquisition settings.')

# Shared apparatus semantics; the autonomous public projection carries the same text.
INSTRUMENT_HELP += ' This is an inversion-recovery, selective-excitation and mixing experiment. Signed integrals retain the signal polarity relative to the reference; recovery delay is measured from the inversion preparation, and the -1 setting omits that preparation.'
HELP += ' This is an inversion-recovery, selective-excitation and mixing experiment. Signed integrals retain the signal polarity relative to the reference; recovery delay is measured from the inversion preparation, and the -1 setting omits that preparation.'
PREDICTION_CONTRACT += ' This is an inversion-recovery, selective-excitation and mixing experiment. Signed integrals retain the signal polarity relative to the reference; recovery delay is measured from the inversion preparation, and the -1 setting omits that preparation.'

DISCOVERY_CONTRACT = ('Determine quantitative six-window NMR signal relationships for the specimen under the available acquisition settings.', 'This is an inversion-recovery, selective-excitation and mixing experiment. Signed integrals retain the signal polarity relative to the reference; recovery delay is measured from the inversion preparation, and the -1 setting omits that preparation. Six windows0..5 correspond to1..6 ppm. Acquisitions report six signed integrals, division0.1 a.u.; the certified reference is1000 a.u. in every window. Anchor -1 is a nonselective acquisition; anchors0..5 excite the corresponding window. Mixing time0.005..0.15 s; diffusion weighting b0..2 in10^9 s/m²; recovery -1 disables recovery weighting, otherwise0..5 s. Recovery weighting requires anchor0..5. Settings are exact. A fresh acquisition creates a new immutable event. Return a six-element vector in window order0..5. No chemical-name assignment is required.', 'anchor, mixing_s, b_value, recovery_s', {'integrals': 'six-element array, a.u.'})
DISCOVERY_PUBLIC_FIELDS = ()
