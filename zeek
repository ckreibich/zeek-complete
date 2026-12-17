# -*- shell-script -*-
# shellcheck shell=bash
#
# This file gets sourced by Bash's completion setup and typically lives in one
# of the following paths:
#
# - /etc/bash_completion.d
# - /usr/local/etc/bash_completion.d
# - /usr/share/bash-completion/completions
#
# Your installation may provide additional locations. A ~/.bash_completion
# script is common for local installation. Also check $BASH_COMPLETION_DIR if
# available. Finally, you can also say "source path/to/this/zeek" in your own
# setups.
#
# This script requires the zeek-complete Python script for all the heavy
# lifting. Make sure it's in your PATH.
#
# This script makes some attempts at portability with older Bash completion
# versions and older Bashs. Ideally you want Bash 4+ and Bash completion at
# least of version 2.12. For very old completion versions, expansion of Zeek's
# globals does not work well due to complications around expanding "::" and "=".

_zeek_complete()
{
    local cmd="$1" cur="$2" prev="$3" words cword

    # This is a workaround to make completion work reasonably well in the
    # presence of "=" and ":" characters in the completions, which are normally
    # considered part of word breaks via the COMP_WORDBREAKS variable, which
    # breaks our handling of globals/redef expansion.
    #
    # See https://stackoverflow.com/a/12495480 as well as the contents of
    # /usr/share/bash-completion/bash_completion or similars.
    #
    # The function availability checks are to fall back to older versions of
    # bash completion (prior to 2.12).

    if declare -F _comp_initialize >/dev/null; then
        _comp_initialize -n : "$@" || return
    elif declare -F _init_completion >/dev/null; then
        _init_completion -n : || return
    fi

    # COMPREPLY is the interface to the complete command for returning
    # completions. Populate it with the output of our script. We put the COMP_
    # variables in the environment since they're not otherwise available to
    # zeek-complete.
    export COMP_TYPE COMP_LINE COMP_POINT

    if type -t mapfile >/dev/null; then
        mapfile -t COMPREPLY < <( zeek-complete "$cmd" "$cur" "$prev" )
    else
        # For very old Bashs:
        IFS=$'\n' read -rd '' -a COMPREPLY < <( zeek-complete "$cmd" "$cur" "$prev" )
    fi

    # Part II of the above workaround:
    if declare -F "_comp_ltrim_colon_completions" > /dev/null; then
        _comp_ltrim_colon_completions "$cur"
    elif declare -F __ltrim_colon_completions >/dev/null; then
        __ltrim_colon_completions "$cur"
    fi
}

if zeek-complete 2>/dev/null; then
    complete -o nospace -F _zeek_complete zeek
fi
