//! The soak's memory probe over this edition (seat advmem), built only with the feature `soak-probe`; never in a shipped build
//! (car-adv-host's tests/panic_feature.rs reads the release DLL for the probe's variable).
//!
//! car-watcher's probe writes one line after a tick, at most every 30 s; this hands it, beside core's own sizes, how many
//! entries each long-lived collection of the runtime and of the capabilities' codes holds, the bytes of this state's own
//! page cache (`adv_cache`; the state attached to core's connection is in `store_cache`) and the size of
//! advanced.sqlite. Numbers and field names only.

use std::sync::{Arc, Weak};

use crate::runtime::Shared;

/// From now on the probe's lines carry this runtime's sizes, while it lives.
pub(crate) fn watch(made: &Arc<Shared>) {
    let held: Weak<Shared> = Arc::downgrade(made);
    car_watcher::probe::more(Box::new(move || {
        held.upgrade().map_or_else(Vec::new, |shared| {
            shared.enter(|runtime| runtime.probe_sizes())
        })
    }));
}
