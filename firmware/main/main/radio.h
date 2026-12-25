// The airband receiver: its chips, its sound and the task that runs them.
#pragma once

#include "receiver.h"

namespace radio {

void start();
skywatch::VoicePort &port();
// The next piece of sound, if there is one.
bool take_audio(skywatch::Audio &audio);

}  // namespace radio
