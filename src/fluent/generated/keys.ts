import '@servicenow/sdk/global'

declare global {
    namespace Now {
        namespace Internal {
            interface Keys extends KeysRegistry {
                explicit: {
                    bom_json: {
                        table: 'sys_module'
                        id: '1e42bed0b3ce41faa0fa385b39601cab'
                    }
                    package_json: {
                        table: 'sys_module'
                        id: 'c919bfaba97b44ef92f0515d3fea8ff9'
                    }
                }
                composite: [
                    {
                        table: 'sys_ui_page'
                        id: '94280363a82d12bb7b50b00002b54e5f'
                        key: {
                            endpoint: 'x_snc_lf_ow_memer.do'
                        }
                    },
                ]
            }
        }
    }
}
