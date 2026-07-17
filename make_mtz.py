#!/usr/bin/env python3
"""Generate a Maltego config bundle (.mtz) that registers the three local
transforms. Re-run after moving the folder or changing the Python command.

    python3 make_mtz.py [--command python3] [--workdir <abs path>] [-o out.mtz]
"""
import argparse
import os
import zipfile

# (transform id, local command name, display name, input entity, description)
TRANSFORMS = [
    ("gitcolombo.AliasToEmails", "gitcolomboaliastoemails",
     "[Gitcolombo] Alias to Emails", "maltego.Alias",
     "Emails behind a GitHub account (by username)."),
    ("gitcolombo.AccountUrlToEmails", "gitcolomboaccounturltoemails",
     "[Gitcolombo] Account URL to Emails", "maltego.URL",
     "Emails behind a GitHub account (by profile URL)."),
    ("gitcolombo.RepoUrlToEmails", "gitcolomborepourltoemails",
     "[Gitcolombo] Repo URL to Emails", "maltego.URL",
     "Emails of all committers in a git repository (by repo URL)."),
]


def transform_xml(tid, params, display, entity, desc, command, workdir):
    return f"""<MaltegoTransform name="{tid}" displayName="{display}" abstract="false" template="false" visibility="public" description="{desc}" author="SocialLinks" requireDisplayInfo="false">
   <TransformAdapter>com.paterva.maltego.transform.protocol.v2api.LocalTransformAdapterV2</TransformAdapter>
   <Properties>
      <Fields>
         <Property name="transform.local.command" type="string" nullable="false" hidden="false" readonly="false" description="The command to execute for this transform" popup="false" abstract="false" visibility="public" auth="false" displayName="Command line">
            <DefaultValue>{command}</DefaultValue>
            <SampleValue></SampleValue>
         </Property>
         <Property name="transform.local.parameters" type="string" nullable="true" hidden="false" readonly="false" description="The parameters to pass to the transform command" popup="false" abstract="false" visibility="public" auth="false" displayName="Command parameters">
            <DefaultValue>project.py local {params}</DefaultValue>
            <SampleValue></SampleValue>
         </Property>
         <Property name="transform.local.working-directory" type="string" nullable="true" hidden="false" readonly="false" description="The working directory used when invoking the executable" popup="false" abstract="false" visibility="public" auth="false" displayName="Working directory">
            <DefaultValue>{workdir}</DefaultValue>
            <SampleValue>/</SampleValue>
         </Property>
         <Property name="transform.local.debug" type="boolean" nullable="true" hidden="false" readonly="false" description="When this is set, the transform's stderr will be routed to the console" popup="false" abstract="false" visibility="public" auth="false" displayName="Show debug info">
            <DefaultValue>true</DefaultValue>
            <SampleValue>false</SampleValue>
         </Property>
      </Fields>
   </Properties>
   <InputConstraints>
      <Entity type="{entity}" min="1" max="1"/>
   </InputConstraints>
   <OutputEntities/>
   <defaultSets>
      <Set name="Local"/>
   </defaultSets>
   <StealthLevel>0</StealthLevel>
</MaltegoTransform>
"""


def settings_xml(params, command, workdir):
    return f"""<TransformSettings enabled="true" disclaimerAccepted="false" showHelp="true" runWithAll="true" favorite="false">
   <Properties>
      <Property name="transform.local.command" type="string" popup="false">{command}</Property>
      <Property name="transform.local.parameters" type="string" popup="false">project.py local {params}</Property>
      <Property name="transform.local.working-directory" type="string" popup="false">{workdir}</Property>
      <Property name="transform.local.debug" type="boolean" popup="false">true</Property>
   </Properties>
</TransformSettings>
"""


def local_tas():
    rows = "\n".join(f'      <Transform name="{tid}"/>' for tid, *_ in TRANSFORMS)
    return f"""<MaltegoServer name="Local" enabled="true" description="Local transforms hosted on this machine" url="http://localhost">
   <LastSync>2026-01-01 00:00:00.000 UTC</LastSync>
   <Protocol version="0.0"/>
   <Authentication type="none"/>
   <Transforms>
{rows}
   </Transforms>
   <Seeds/>
</MaltegoServer>
"""


VERSION_PROPS = (
    "maltego.client.version=4.6.0\n"
    "maltego.client.subtitle=\n"
    "maltego.pandora.version=1.4.1\n"
    "maltego.graph.version=1.2\n"
)


def build(command, workdir, out):
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("version.properties", VERSION_PROPS)
        z.writestr("Servers/Local.tas", local_tas())
        for tid, params, display, entity, desc in TRANSFORMS:
            base = f"TransformRepositories/Local/{tid}"
            z.writestr(base + ".transform",
                       transform_xml(tid, params, display, entity, desc, command, workdir))
            z.writestr(base + ".transformsettings",
                       settings_xml(params, command, workdir))
    print(f"wrote {out}\n  command : {command}\n  workdir : {workdir}")


if __name__ == "__main__":
    here = os.path.dirname(os.path.abspath(__file__))
    ap = argparse.ArgumentParser()
    ap.add_argument("--command", default="python3",
                    help="interpreter that has requirements.txt installed")
    ap.add_argument("--workdir", default=here,
                    help="absolute path to this folder (default: alongside this script)")
    ap.add_argument("-o", "--out", default=os.path.join(here, "gitcolombo.mtz"))
    a = ap.parse_args()
    build(a.command, a.workdir, a.out)
